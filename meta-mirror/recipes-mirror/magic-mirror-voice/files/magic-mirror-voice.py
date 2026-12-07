#!/usr/bin/env python3
import argparse
import asyncio
from collections import deque
import json
import math
import socket
import sys
import time
from pathlib import Path

import numpy as np
import sounddevice as sd
import webrtcvad
from google import genai
from google.genai import types
from openwakeword.model import Model

try:
    from vosk import KaldiRecognizer, Model as VoskModel
except ImportError:
    KaldiRecognizer = None
    VoskModel = None


MIRROR_ACTIONS = (
    "youtube.play",
    "youtube.pause",
    "youtube.resume",
    "youtube.close",
    "mirror.showWeather",
    "mirror.hideWeather",
)


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="/etc/magic-mirror/voice.json")
    return parser.parse_args()


def load_config(path):
    with open(path, encoding="utf-8") as config_file:
        return json.load(config_file)


class Bridge:
    def __init__(self, socket_path):
        self.socket_path = socket_path
        self.connection = None

    def connect(self):
        while self.connection is None:
            connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                connection.connect(self.socket_path)
                self.connection = connection
            except OSError:
                connection.close()
                time.sleep(1)

    def notify(self, message):
        data = (json.dumps(message) + "\n").encode("utf-8")
        while True:
            self.connect()
            try:
                self.connection.sendall(data)
                return
            except OSError:
                self.connection.close()
                self.connection = None


def strip_wake_word(transcript, wake_word):
    text = " ".join(transcript.strip().split())
    wake = " ".join(wake_word.lower().split())
    if text.lower() == wake:
        return ""
    if text.lower().startswith(f"{wake} "):
        return text[len(wake):].strip()
    return text


def local_command(transcript):
    text = " ".join(transcript.lower().split())
    for prefix in ("play ", "open ", "start "):
        for suffix in (" on youtube", " from youtube"):
            if text.startswith(prefix) and text.endswith(suffix):
                query = text[len(prefix):-len(suffix)].strip()
                if query:
                    return {"action": "youtube.play", "query": query}
    if text in ("pause", "pause video", "pause music"):
        return {"action": "youtube.pause"}
    if text in ("resume", "continue", "resume video", "play video"):
        return {"action": "youtube.resume"}
    if text in ("close video", "close youtube", "stop video", "back to mirror"):
        return {"action": "youtube.close"}
    if "hide weather" in text:
        return {"action": "mirror.hideWeather"}
    if "weather" in text and any(word in text for word in ("show", "open", "display")):
        return {"action": "mirror.showWeather"}
    return None


class LocalRecognizer:
    def __init__(self, config):
        self.model = None
        self.sample_rate = config["sampleRate"]
        model_path = Path(config.get("localSttModelPath", ""))
        if VoskModel is None or not model_path.is_dir():
            return
        self.model = VoskModel(str(model_path))

    @property
    def available(self):
        return self.model is not None

    def recognize(self, audio):
        recognizer = KaldiRecognizer(self.model, self.sample_rate)
        recognizer.SetWords(False)
        recognizer.AcceptWaveform(audio)
        result = json.loads(recognizer.FinalResult())
        return result.get("text", "").strip()


class GeminiConversation:
    def __init__(self, config):
        self.config = config
        self.api_key = None
        api_key_path = Path(config["geminiApiKeyFile"])
        if api_key_path.is_file():
            self.api_key = api_key_path.read_text(encoding="utf-8").strip()
        self.client_context = None
        self.client = None
        self.session_context = None
        self.session = None

    @property
    def available(self):
        return bool(self.api_key)

    def _live_config(self):
        mirror_tool = types.Tool(
            function_declarations=[
                types.FunctionDeclaration(
                    name="control_mirror",
                    description="Perform a supported Magic Mirror action.",
                    parameters=types.Schema(
                        type=types.Type.OBJECT,
                        properties={
                            "action": types.Schema(
                                type=types.Type.STRING,
                                enum=list(MIRROR_ACTIONS),
                            ),
                            "query": types.Schema(
                                type=types.Type.STRING,
                                description="Search title for a YouTube play action.",
                            ),
                        },
                        required=["action"],
                    ),
                )
            ]
        )
        return types.LiveConnectConfig(
            response_modalities=["AUDIO"],
            input_audio_transcription=types.AudioTranscriptionConfig(),
            output_audio_transcription=types.AudioTranscriptionConfig(),
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name=self.config["geminiVoice"]
                    )
                )
            ),
            tools=[mirror_tool],
            system_instruction=(
                "You are the concise voice assistant for a smart mirror. "
                "Use control_mirror when the user asks to play, pause, resume, or close "
                "a YouTube video, or show or hide the weather. Maintain context across "
                f"turns and reply in {self.config['languageCode']}."
            ),
        )

    async def connect(self):
        if self.session is not None or not self.available:
            return
        self.client_context = genai.Client(api_key=self.api_key).aio
        self.client = await self.client_context.__aenter__()
        self.session_context = self.client.live.connect(
            model=self.config["geminiModel"],
            config=self._live_config(),
        )
        try:
            self.session = await self.session_context.__aenter__()
        except Exception:
            await self.close()
            raise

    async def close(self):
        if self.session_context is not None:
            await self.session_context.__aexit__(None, None, None)
            self.session = None
            self.session_context = None
        if self.client_context is not None:
            await self.client_context.__aexit__(None, None, None)
            self.client = None
            self.client_context = None

    async def ask(self, audio, execute_function):
        await self.connect()
        if self.session is None:
            raise RuntimeError("Gemini is unavailable because no API key is configured")

        await self.session.send_realtime_input(
            audio=types.Blob(
                data=audio,
                mime_type=f"audio/pcm;rate={self.config['sampleRate']}",
            )
        )
        await self.session.send_realtime_input(audio_stream_end=True)

        response_audio = bytearray()
        transcript_parts = []
        tool_calls_executed = False
        async for response in self.session.receive():
            tool_call = response.tool_call
            if tool_call and tool_call.function_calls:
                tool_calls_executed = True
                function_responses = []
                for function_call in tool_call.function_calls:
                    result = execute_function(
                        function_call.name,
                        dict(function_call.args or {}),
                    )
                    function_responses.append(
                        types.FunctionResponse(
                            id=function_call.id,
                            name=function_call.name,
                            response=result,
                        )
                    )
                await self.session.send_tool_response(
                    function_responses=function_responses
                )

            server_content = response.server_content
            if server_content is None:
                continue
            input_transcription = server_content.input_transcription
            if input_transcription and input_transcription.text:
                transcript_parts.append(input_transcription.text)
            model_turn = server_content.model_turn
            if model_turn:
                for part in model_turn.parts:
                    if part.inline_data and part.inline_data.data:
                        response_audio.extend(part.inline_data.data)
            if server_content.turn_complete:
                break

        return (
            "".join(transcript_parts).strip(),
            bytes(response_audio),
            tool_calls_executed,
        )


class VoiceActivityDetector:
    def __init__(self, config):
        self.sample_rate = config["sampleRate"]
        if self.sample_rate not in (8000, 16000, 32000, 48000):
            raise ValueError(f"WebRTC VAD does not support sample rate {self.sample_rate}")
        self.vad = webrtcvad.Vad(int(config.get("vadAggressiveness", 2)))
        self.frame_samples = int(self.sample_rate * 0.02)
        self.speech_frame_fraction = float(config.get("vadSpeechFrameFraction", 0.25))

    def is_speech(self, audio):
        if isinstance(audio, (bytes, bytearray, memoryview)):
            samples = np.frombuffer(audio, dtype=np.int16)
        else:
            samples = np.asarray(audio, dtype=np.int16).reshape(-1)
        speech_frames = 0
        frame_count = 0
        for offset in range(0, len(samples) - self.frame_samples + 1, self.frame_samples):
            frame_count += 1
            frame = samples[offset:offset + self.frame_samples].tobytes()
            speech_frames += self.vad.is_speech(frame, self.sample_rate)
        return frame_count > 0 and speech_frames >= math.ceil(
            frame_count * self.speech_frame_fraction
        )


def play_audio(config, audio):
    if not audio:
        return
    samples = np.frombuffer(audio, dtype=np.int16)
    sd.play(
        samples,
        samplerate=config["playbackSampleRate"],
        device=config.get("outputDevice"),
        blocking=True,
    )


def wait_for_wake_word(config, wake_model, bridge, stream, vad):
    block_size = int(config.get("audioBlockSize", 1280))
    block_duration = block_size / config["sampleRate"]
    pre_roll_size = max(
        1,
        math.ceil(float(config.get("preRollSeconds", 0.75)) / block_duration),
    )
    pre_roll = deque(maxlen=pre_roll_size)
    bridge.notify({"action": "voice.listening", "wakeWord": config["wakeWord"]})

    while True:
        audio, _ = stream.read(block_size)
        pcm = np.asarray(audio).reshape(-1).tobytes()
        pre_roll.append(pcm)
        scores = wake_model.predict(np.frombuffer(pcm, dtype=np.int16))
        if max(scores.values(), default=0.0) >= config["threshold"]:
            wake_model.reset()
            return b"".join(pre_roll), vad


def capture_after_wake(config, stream, pre_roll, vad):
    block_size = int(config.get("audioBlockSize", 1280))
    block_duration = block_size / config["sampleRate"]
    chunks = [pre_roll]
    speech_detected = False
    silence_duration = 0.0
    recorded_duration = 0.0

    while recorded_duration < float(config.get("maxRecordSeconds", 15.0)):
        audio, _ = stream.read(block_size)
        pcm = np.asarray(audio).reshape(-1).tobytes()
        chunks.append(pcm)
        recorded_duration += block_duration

        if vad.is_speech(pcm):
            speech_detected = True
            silence_duration = 0.0
        elif speech_detected:
            silence_duration += block_duration
            if silence_duration >= float(config.get("silenceSeconds", 0.9)):
                break
        elif recorded_duration >= float(config.get("initialSilenceSeconds", 2.5)):
            break

    return b"".join(chunks)


def execute_mirror_function(bridge, name, arguments):
    if name != "control_mirror":
        return {"success": False, "error": f"Unknown function: {name}"}
    action = arguments.get("action")
    query = str(arguments.get("query", "")).strip()
    if action not in MIRROR_ACTIONS:
        return {"success": False, "error": f"Unsupported action: {action}"}
    if action == "youtube.play" and not query:
        return {"success": False, "error": "A YouTube query is required"}

    command = {"action": action}
    if query:
        command["query"] = query
    bridge.notify(command)
    return {"success": True, **command}


async def run(config):
    wake_model = Model(
        wakeword_models=[config["wakeModel"]],
        inference_framework="onnx",
    )
    bridge = Bridge(config["socketPath"])
    vad = VoiceActivityDetector(config)
    local_recognizer = LocalRecognizer(config)
    gemini = GeminiConversation(config)
    if not local_recognizer.available and not gemini.available:
        raise RuntimeError("Neither a local speech model nor a Gemini API key is available")

    with sd.InputStream(
        samplerate=config["sampleRate"],
        channels=1,
        dtype="int16",
        device=config.get("inputDevice"),
        blocksize=int(config.get("audioBlockSize", 1280)),
    ) as stream:
        while True:
            pre_roll, vad = wait_for_wake_word(
                config, wake_model, bridge, stream, vad
            )
            bridge.notify({"action": "voice.active"})
            audio = capture_after_wake(config, stream, pre_roll, vad)

            local_transcript = ""
            command = None
            if local_recognizer.available:
                raw_transcript = local_recognizer.recognize(audio)
                local_transcript = strip_wake_word(raw_transcript, config["wakeWord"])
                command = local_command(local_transcript)
            if command:
                bridge.notify({"action": "voice.transcript", "text": local_transcript})
                bridge.notify(command)
                continue

            if not gemini.available:
                bridge.notify({
                    "action": "voice.error",
                    "message": "Command not recognized locally and Gemini is unavailable",
                })
                continue

            try:
                transcript, response_audio, tool_calls_executed = await gemini.ask(
                    audio,
                    lambda name, arguments: execute_mirror_function(
                        bridge, name, arguments
                    ),
                )
                if transcript:
                    bridge.notify({"action": "voice.transcript", "text": transcript})
                    command = local_command(transcript)
                    if command and not tool_calls_executed:
                        bridge.notify(command)
                play_audio(config, response_audio)
            except Exception as error:
                await gemini.close()
                print(f"Gemini request failed: {error}", file=sys.stderr, flush=True)
                bridge.notify({"action": "voice.error", "message": str(error)})
            finally:
                bridge.notify({"action": "voice.listening", "wakeWord": config["wakeWord"]})


def main():
    args = parse_args()
    config = load_config(args.config)
    asyncio.run(run(config))


if __name__ == "__main__":
    main()
