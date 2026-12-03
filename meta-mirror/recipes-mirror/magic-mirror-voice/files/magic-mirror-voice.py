#!/usr/bin/env python3
import argparse
import json
import socket
import sys
import time
from pathlib import Path

import numpy as np
import sounddevice as sd
from google.assistant.embedded.v1alpha2 import embedded_assistant_pb2 as assistant_pb2
from google.assistant.embedded.v1alpha2 import embedded_assistant_pb2_grpc as assistant_grpc
from google.auth.transport.grpc import secure_authorized_channel
from google.oauth2.credentials import Credentials
from openwakeword.model import Model

ASSISTANT_ENDPOINT = "embeddedassistant.googleapis.com"
ASSISTANT_SCOPE = "https://www.googleapis.com/auth/assistant-sdk-prototype"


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


class Assistant:
    def __init__(self, config):
        credentials_path = Path(config["credentialsPath"])
        if not credentials_path.is_file():
            raise RuntimeError(f"Missing Google Assistant credentials: {credentials_path}")
        if not config.get("projectId") or not config.get("deviceModelId"):
            raise RuntimeError("projectId and deviceModelId are required in voice.json")

        credentials = Credentials.from_authorized_user_file(
            str(credentials_path), scopes=[ASSISTANT_SCOPE]
        )
        channel = secure_authorized_channel(credentials, None, ASSISTANT_ENDPOINT)
        self.stub = assistant_grpc.EmbeddedAssistantStub(channel)
        self.config = config
        self.conversation_state = b""

    def requests(self, audio):
        audio_in = assistant_pb2.AudioInConfig(
            encoding=assistant_pb2.AudioInConfig.LINEAR16,
            sample_rate_hertz=self.config["sampleRate"],
        )
        audio_out = assistant_pb2.AudioOutConfig(
            encoding=assistant_pb2.AudioOutConfig.LINEAR16,
            sample_rate_hertz=self.config["sampleRate"],
            volume_percentage=100,
        )
        yield assistant_pb2.AssistRequest(
            config=assistant_pb2.AssistConfig(
                audio_in_config=audio_in,
                audio_out_config=audio_out,
                dialog_state_in=assistant_pb2.DialogStateIn(
                    language_code=self.config["languageCode"],
                    conversation_state=self.conversation_state,
                    is_new_conversation=not bool(self.conversation_state),
                ),
                device_config=assistant_pb2.DeviceConfig(
                    device_id=self.config["deviceId"],
                    device_model_id=self.config["deviceModelId"],
                ),
                debug_config=assistant_pb2.DebugConfig(return_debug_info=False),
            )
        )
        for offset in range(0, len(audio), 6400):
            yield assistant_pb2.AssistRequest(audio_in=audio[offset:offset + 6400])

    def ask(self, audio):
        response_audio = bytearray()
        transcript = ""
        for response in self.stub.Assist(self.requests(audio), timeout=30):
            if response.audio_out.audio_data:
                response_audio.extend(response.audio_out.audio_data)
            if response.dialog_state_out.conversation_state:
                self.conversation_state = response.dialog_state_out.conversation_state
            if response.speech_results:
                transcript = response.speech_results[-1].transcript
        return transcript, bytes(response_audio)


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
        samplerate=config["sampleRate"],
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
    wake_model = Model(wakeword_models=[config["wakeModel"]])
    assistant = Assistant(config)
    bridge = Bridge(config["socketPath"])

    while True:
        wait_for_wake_word(config, wake_model, bridge)
        bridge.notify({"action": "voice.active"})
        try:
            audio = capture_audio(config, config["recordSeconds"])
            transcript, response_audio = assistant.ask(audio)
            if transcript:
                bridge.notify({"action": "voice.transcript", "text": transcript})
                command = local_command(transcript)
                if command:
                    bridge.notify(command)
            play_audio(config, response_audio)
        except Exception as error:
            print(f"Assistant request failed: {error}", file=sys.stderr, flush=True)
            bridge.notify({"action": "voice.error", "message": str(error)})
        finally:
            bridge.notify({"action": "voice.listening", "wakeWord": config["wakeWord"]})


if __name__ == "__main__":
    main()
