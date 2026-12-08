#!/usr/bin/env python3
import argparse
import asyncio
import json
import math
import re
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
from scipy.signal import resample_poly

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


def strip_wake_word(transcript, wake_word, aliases=None):
    text = " ".join(transcript.strip().split())
    wake_phrases = [wake_word, *(aliases or ())]
    for _ in range(3):
        stripped = False
        for phrase in wake_phrases:
            words = re.findall(r"[\w']+", phrase.casefold())
            if not words:
                continue
            pattern = r"^\s*" + r"[\W_]+".join(map(re.escape, words))
            pattern += r"(?:[\W_]+|$)"
            match = re.match(pattern, text, flags=re.IGNORECASE)
            if match:
                text = text[match.end():].strip()
                stripped = True
                break
        if not stripped:
            break
    return text


def local_command_response(command):
    action = command["action"]
    responses = {
        "youtube.play": f"Playing {command.get('query', '')} on YouTube.",
        "youtube.pause": "Video paused.",
        "youtube.resume": "Resuming video.",
        "youtube.close": "Video closed.",
        "mirror.showWeather": "Showing the weather.",
        "mirror.hideWeather": "Hiding the weather.",
    }
    return responses.get(action, "Command completed.")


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
        model_path_text = str(config.get("localSttModelPath", "")).strip()
        if VoskModel is None or not model_path_text:
            return
        model_path = Path(model_path_text)
        if not model_path.is_dir():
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
        self.connected_at = None
        self.turn_task = None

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
            self.connected_at = time.monotonic()
        except Exception:
            await self.close()
            raise

    async def close(self):
        if self.turn_task is not None:
            self.turn_task.cancel()
            try:
                await self.turn_task
            except asyncio.CancelledError:
                pass
            self.turn_task = None
        if self.session_context is not None:
            await self.session_context.__aexit__(None, None, None)
            self.session = None
            self.session_context = None
        if self.client_context is not None:
            await self.client_context.__aexit__(None, None, None)
            self.client = None
            self.client_context = None
        self.connected_at = None

    async def _receive_turn(
        self,
        execute_function,
        audio_callback,
        transcript_callback,
    ):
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
                if transcript_callback is not None:
                    transcript_callback("input", input_transcription.text)
            output_transcription = getattr(server_content, "output_transcription", None)
            if output_transcription and output_transcription.text:
                if transcript_callback is not None:
                    transcript_callback("output", output_transcription.text)
            model_turn = server_content.model_turn
            if model_turn:
                for part in model_turn.parts:
                    if part.inline_data and part.inline_data.data:
                        response_audio.extend(part.inline_data.data)
                        if audio_callback is not None:
                            audio_callback(part.inline_data.data)
            if server_content.turn_complete:
                break

        return (
            "".join(transcript_parts).strip(),
            bytes(response_audio),
            tool_calls_executed,
        )

    async def begin_turn(
        self,
        execute_function,
        audio_callback=None,
        transcript_callback=None,
    ):
        max_age = float(self.config.get("geminiSessionMaxSeconds", 480))
        if (
            self.session is not None
            and self.connected_at is not None
            and time.monotonic() - self.connected_at >= max_age
        ):
            await self.close()
        await self.connect()
        if self.session is None:
            raise RuntimeError("Gemini is unavailable because no API key is configured")
        if self.turn_task is not None:
            raise RuntimeError("A Gemini turn is already active")
        self.turn_task = asyncio.create_task(
            self._receive_turn(
                execute_function,
                audio_callback,
                transcript_callback,
            )
        )

    async def send_turn_audio(self, audio):
        if self.session is None or not audio:
            return
        await self.session.send_realtime_input(
            audio=types.Blob(
                data=audio,
                mime_type=f"audio/pcm;rate={self.config['sampleRate']}",
            )
        )

    async def finish_turn(self):
        if self.session is None or self.turn_task is None:
            raise RuntimeError("No Gemini turn is active")
        await self.session.send_realtime_input(audio_stream_end=True)
        turn_task = self.turn_task
        self.turn_task = None
        return await turn_task

    async def ask(
        self,
        audio,
        execute_function,
        audio_callback=None,
        transcript_callback=None,
    ):
        await self.begin_turn(
            execute_function,
            audio_callback,
            transcript_callback,
        )
        await self.send_turn_audio(audio)
        return await self.finish_turn()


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


def resample_audio(samples, input_sample_rate, output_sample_rate):
    if input_sample_rate == output_sample_rate:
        return np.asarray(samples, dtype=np.int16).reshape(-1)
    gcd = math.gcd(input_sample_rate, output_sample_rate)
    return np.clip(
        resample_poly(
            samples,
            output_sample_rate // gcd,
            input_sample_rate // gcd,
        ),
        -32768,
        32767,
    ).astype(np.int16)


def play_audio(config, audio):
    if not audio:
        return
    samples = np.frombuffer(audio, dtype=np.int16)
    playback_sample_rate = int(config["playbackSampleRate"])
    output_sample_rate = int(config.get("outputSampleRate", playback_sample_rate))
    samples = resample_audio(samples, playback_sample_rate, output_sample_rate)
    sd.play(
        samples,
        samplerate=output_sample_rate,
        device=config.get("outputDevice"),
        blocking=True,
    )


def read_audio_block(config, stream, frames):
    input_sample_rate = int(config.get("inputSampleRate", config["sampleRate"]))
    output_sample_rate = int(config["sampleRate"])
    input_frames = math.ceil(frames * input_sample_rate / output_sample_rate)
    audio, _ = stream.read(input_frames)
    samples = np.asarray(audio, dtype=np.int16).reshape(-1)
    samples = resample_audio(samples, input_sample_rate, output_sample_rate)
    return samples[:frames].tobytes()


def wait_for_wake_word(config, wake_model, bridge, stream):
    block_size = int(config.get("audioBlockSize", 1280))
    pre_roll_seconds = max(0.0, float(config.get("preRollSeconds", 0.8)))
    pre_roll_bytes = max(2, math.ceil(pre_roll_seconds * config["sampleRate"]) * 2)
    pre_roll = bytearray()
    listening_message = {"action": "voice.listening", "wakeWord": config["wakeWord"]}
    next_status = 0.0

    while True:
        now = time.monotonic()
        if now >= next_status:
            bridge.notify(listening_message)
            next_status = now + 1.0
        pcm = read_audio_block(config, stream, block_size)
        pre_roll.extend(pcm)
        if len(pre_roll) > pre_roll_bytes:
            del pre_roll[:-pre_roll_bytes]

        scores = wake_model.predict(np.frombuffer(pcm, dtype=np.int16))
        if max(scores.values(), default=0.0) >= config["threshold"]:
            wake_model.reset()
            return bytes(pre_roll)


async def capture_after_wake(
    config,
    stream,
    pre_roll,
    vad,
    initial_silence_seconds=None,
    audio_callback=None,
):
    sample_rate = config["sampleRate"]
    block_size = int(config.get("audioBlockSize", 1280))
    max_frames = int(float(config.get("maxRecordSeconds", 15.0)) * sample_rate)
    pre_roll = pre_roll[-max_frames * 2:]
    chunks = [pre_roll]
    recorded_frames = len(pre_roll) // 2
    capture_start_frames = recorded_frames
    speech_detected = False
    silence_duration = 0.0

    if initial_silence_seconds is None:
        initial_silence_seconds = float(config.get("initialSilenceSeconds", 2.5))
    if audio_callback is not None:
        await audio_callback(pre_roll)

    while recorded_frames < max_frames:
        frames_to_read = min(block_size, max_frames - recorded_frames)
        pcm = read_audio_block(config, stream, frames_to_read)
        chunks.append(pcm)
        if audio_callback is not None:
            await audio_callback(pcm)
        block_frames = len(pcm) // 2
        recorded_frames += block_frames
        block_duration = block_frames / sample_rate

        if vad.is_speech(pcm):
            speech_detected = True
            silence_duration = 0.0
        elif speech_detected:
            silence_duration += block_duration
            if silence_duration >= float(config.get("silenceSeconds", 0.9)):
                break
        elif (recorded_frames - capture_start_frames) / sample_rate >= initial_silence_seconds:
            break

    return b"".join(chunks), speech_detected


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

    if gemini.available:
        try:
            await gemini.connect()
        except Exception as error:
            print(f"Gemini preconnect failed: {error}", file=sys.stderr, flush=True)
            await gemini.close()

    sample_rate = int(config["sampleRate"])
    input_sample_rate = int(config.get("inputSampleRate", sample_rate))
    input_block_size = math.ceil(
        int(config.get("audioBlockSize", 1280)) * input_sample_rate / sample_rate
    )
    with sd.InputStream(
        samplerate=input_sample_rate,
        channels=1,
        dtype="int16",
        device=config.get("inputDevice"),
        blocksize=input_block_size,
    ) as stream:
        while True:
            pre_roll = wait_for_wake_word(config, wake_model, bridge, stream)
            is_follow_up = False

            while True:
                if not stream.active:
                    stream.start()
                bridge.notify({"action": "voice.active"})
                initial_silence = (
                    float(config.get("followUpSeconds", 5.0))
                    if is_follow_up
                    else None
                )
                try:
                    def stream_transcript(kind, text):
                        speaker = "You" if kind == "input" else "Jarvis"
                        bridge.notify({
                            "action": "voice.transcript",
                            "text": f"{speaker}: {text}",
                        })

                    with sd.OutputStream(
                        samplerate=int(config.get("outputSampleRate", config["playbackSampleRate"])),
                        channels=1,
                        dtype="int16",
                        device=config.get("outputDevice"),
                    ) as output_stream:
                        def stream_response_audio(chunk):
                            samples = np.frombuffer(chunk, dtype=np.int16)
                            output_sample_rate = int(
                                config.get("outputSampleRate", config["playbackSampleRate"])
                            )
                            samples = resample_audio(
                                samples,
                                int(config["playbackSampleRate"]),
                                output_sample_rate,
                            )
                            output_stream.write(samples)

                        stream_gemini = gemini.available and not local_recognizer.available
                        if stream_gemini:
                            await gemini.begin_turn(
                                lambda name, arguments: execute_mirror_function(
                                    bridge, name, arguments
                                ),
                                stream_response_audio,
                                stream_transcript,
                            )

                        audio, speech_detected = await capture_after_wake(
                            config,
                            stream,
                            pre_roll,
                            vad,
                            initial_silence,
                            gemini.send_turn_audio if stream_gemini else None,
                        )
                        stream.abort()
                        pre_roll = b""

                        if not speech_detected:
                            if gemini.turn_task is not None:
                                await gemini.close()
                            if not is_follow_up:
                                bridge.notify({
                                    "action": "voice.error",
                                    "message": "No speech detected",
                                })
                            break

                        local_transcript = ""
                        command = None
                        if local_recognizer.available:
                            raw_transcript = local_recognizer.recognize(audio)
                            local_transcript = strip_wake_word(
                                raw_transcript,
                                config["wakeWord"],
                                config.get("wakeWordAliases", ()),
                            )
                            command = local_command(local_transcript)
                        if command:
                            bridge.notify({
                                "action": "voice.transcript",
                                "text": f"You: {local_transcript}",
                            })
                            bridge.notify(command)
                            bridge.notify({
                                "action": "voice.transcript",
                                "text": f"Jarvis: {local_command_response(command)}",
                            })
                            break

                        if not gemini.available:
                            bridge.notify({
                                "action": "voice.error",
                                "message": "Command not recognized locally and Gemini is unavailable",
                            })
                            break

                        if stream_gemini:
                            transcript, _, tool_calls_executed = await gemini.finish_turn()
                        else:
                            transcript, _, tool_calls_executed = await gemini.ask(
                                audio,
                                lambda name, arguments: execute_mirror_function(
                                    bridge, name, arguments
                                ),
                                stream_response_audio,
                                stream_transcript,
                            )
                        if transcript:
                            command = local_command(transcript)
                            if command and not tool_calls_executed:
                                bridge.notify(command)
                except Exception as error:
                    await gemini.close()
                    if stream.active:
                        stream.abort()
                    print(f"Gemini request failed: {error}", file=sys.stderr, flush=True)
                    bridge.notify({"action": "voice.error", "message": str(error)})
                    break

                is_follow_up = True
                if float(config.get("followUpSeconds", 5.0)) <= 0.0:
                    break

            if not stream.active:
                stream.start()
            if gemini.available:
                await gemini.close()
                try:
                    await gemini.connect()
                except Exception as error:
                    print(f"Gemini reconnect failed: {error}", file=sys.stderr, flush=True)
                    await gemini.close()
            bridge.notify({"action": "voice.ready", "wakeWord": config["wakeWord"]})


def main():
    args = parse_args()
    config = load_config(args.config)
    asyncio.run(run(config))


if __name__ == "__main__":
    main()
