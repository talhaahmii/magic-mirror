#!/usr/bin/env python3
import argparse
import asyncio
import json
import socket
import sys
import time
from pathlib import Path

import numpy as np
import sounddevice as sd
from google import genai
from google.genai import types
from openwakeword.model import Model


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


def local_command(transcript):
    text = " ".join(transcript.lower().split())
    for prefix in ("play ", "open ", "start "):
        for suffix in (" on youtube", " from youtube"):
            if text.startswith(prefix) and text.endswith(suffix):
                return {"action": "youtube.play", "query": text[len(prefix):-len(suffix)].strip()}
    if text in ("pause", "pause video", "pause music"):
        return {"action": "youtube.pause"}
    if text in ("resume", "continue", "resume video", "play video"):
        return {"action": "youtube.resume"}
    if text in ("close video", "close youtube", "stop video", "back to mirror"):
        return {"action": "youtube.close"}
    if "weather" in text and any(word in text for word in ("show", "open", "display")):
        return {"action": "mirror.showWeather"}
    if "hide weather" in text:
        return {"action": "mirror.hideWeather"}
    return None


class GeminiConversation:
    def __init__(self, config):
        api_key_path = Path(config["geminiApiKeyFile"])
        if not api_key_path.is_file():
            raise RuntimeError(f"Missing Gemini API key file: {api_key_path}")
        self.api_key = api_key_path.read_text(encoding="utf-8").strip()
        if not self.api_key:
            raise RuntimeError(f"Gemini API key file is empty: {api_key_path}")
        self.config = config

    async def _ask(self, audio):
        live_config = types.LiveConnectConfig(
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
            system_instruction=(
                "You are the concise voice assistant for a smart mirror. "
                f"Reply in {self.config['languageCode']}."
            ),
        )
        response_audio = bytearray()
        transcript = ""

        async with genai.Client(api_key=self.api_key).aio as client:
            async with client.live.connect(
                model=self.config["geminiModel"],
                config=live_config,
            ) as session:
                await session.send_realtime_input(
                    audio=types.Blob(
                        data=audio,
                        mime_type=f"audio/pcm;rate={self.config['sampleRate']}",
                    )
                )
                await session.send_realtime_input(audio_stream_end=True)

                async for response in session.receive():
                    server_content = response.server_content
                    if server_content is None:
                        continue
                    input_transcription = server_content.input_transcription
                    if input_transcription and input_transcription.text:
                        transcript = input_transcription.text
                    model_turn = server_content.model_turn
                    if model_turn:
                        for part in model_turn.parts:
                            if part.inline_data and part.inline_data.data:
                                response_audio.extend(part.inline_data.data)
                    if server_content.turn_complete:
                        break

        return transcript, bytes(response_audio)

    def ask(self, audio):
        return asyncio.run(self._ask(audio))


def capture_audio(config, seconds):
    sample_rate = config["sampleRate"]
    frames = int(seconds * sample_rate)
    audio = sd.rec(
        frames,
        samplerate=sample_rate,
        channels=1,
        dtype="int16",
        device=config.get("inputDevice"),
        blocking=True,
    )
    return np.asarray(audio).reshape(-1).tobytes()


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


def wait_for_wake_word(config, wake_model, bridge):
    bridge.notify({"action": "voice.listening", "wakeWord": config["wakeWord"]})
    with sd.InputStream(
        samplerate=config["sampleRate"],
        channels=1,
        dtype="int16",
        device=config.get("inputDevice"),
        blocksize=1280,
    ) as stream:
        while True:
            audio, _ = stream.read(1280)
            scores = wake_model.predict(np.asarray(audio).reshape(-1))
            if max(scores.values(), default=0.0) >= config["threshold"]:
                return


def main():
    args = parse_args()
    config = load_config(args.config)
    wake_model = Model(
        wakeword_models=[config["wakeModel"]],
        inference_framework="onnx",
    )
    gemini = GeminiConversation(config)
    bridge = Bridge(config["socketPath"])

    while True:
        wait_for_wake_word(config, wake_model, bridge)
        bridge.notify({"action": "voice.active"})
        try:
            audio = capture_audio(config, config["recordSeconds"])
            transcript, response_audio = gemini.ask(audio)
            if transcript:
                bridge.notify({"action": "voice.transcript", "text": transcript})
                command = local_command(transcript)
                if command:
                    bridge.notify(command)
            play_audio(config, response_audio)
        except Exception as error:
            print(f"Gemini request failed: {error}", file=sys.stderr, flush=True)
            bridge.notify({"action": "voice.error", "message": str(error)})
        finally:
            bridge.notify({"action": "voice.listening", "wakeWord": config["wakeWord"]})


if __name__ == "__main__":
    main()
