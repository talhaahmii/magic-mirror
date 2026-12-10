#!/usr/bin/env python3
import argparse
import asyncio
import importlib.util
from importlib.machinery import SourceFileLoader
from pathlib import Path
import sys
import time

import numpy as np
import sounddevice as sd

VOICE_PROGRAM = Path("/usr/bin/magic-mirror-voice")


def load_voice_module():
    loader = SourceFileLoader("magic_mirror_voice", str(VOICE_PROGRAM))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    if spec is None:
        raise RuntimeError(f"Cannot load voice service from {VOICE_PROGRAM}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def record_clip(voice, config, prompt, seconds=5.0):
    print(f"\n{prompt}", flush=True)
    time.sleep(1.0)
    print(f"Recording for {seconds:g} seconds...", flush=True)
    sample_rate = int(config["sampleRate"])
    input_sample_rate = int(config.get("inputSampleRate", sample_rate))
    frames = int(seconds * input_sample_rate)
    audio = sd.rec(
        frames,
        samplerate=input_sample_rate,
        channels=1,
        dtype="int16",
        device=config.get("inputDevice"),
        blocking=True,
    )
    samples = np.asarray(audio, dtype=np.int16).reshape(-1)
    return voice.resample_audio(samples, input_sample_rate, sample_rate).tobytes()


async def run(args):
    voice = load_voice_module()
    config = voice.load_config(args.config)
    config["inputSampleRate"] = voice.select_audio_sample_rate(config, "input")
    config["outputSampleRate"] = voice.select_audio_sample_rate(config, "output")
    socket_path = Path(config["socketPath"])
    if not socket_path.exists():
        raise RuntimeError(f"Qt voice socket is unavailable: {socket_path}")

    input_device = config.get("inputDevice")
    output_device = config.get("outputDevice")
    print(
        f"Input selector: {input_device!r}; output selector: {output_device!r}",
        flush=True,
    )
    if not args.skip_speaker:
        print("Playing speaker test tone (440 Hz for 1 second)...", flush=True)
        sample_rate = int(config["playbackSampleRate"])
        samples = np.sin(
            2.0 * np.pi * 440.0
            * np.arange(sample_rate, dtype=np.float64) / sample_rate
        )
        tone = np.clip(samples * 3276, -32768, 32767).astype("<i2")
        voice.play_audio(config, tone.tobytes())
        print("If the tone was not audible, check the selected PulseAudio sink")

    recognizer = voice.LocalRecognizer(config)
    vad = voice.VoiceActivityDetector(config)
    gemini = voice.GeminiConversation(config)
    bridge = voice.Bridge(config["socketPath"])

    first_audio = record_clip(
        voice,
        config,
        "Speak: 'Hey Jarvis, show the weather.'",
    )
    if not vad.is_speech(first_audio):
        raise RuntimeError("Microphone/VAD test failed: no speech detected")
    if recognizer.available:
        local_transcript = recognizer.recognize(first_audio)
        command = voice.local_command(local_transcript)
        print(f"Vosk command text: {local_transcript or '<empty>'}")
        print(f"Vosk command: {command or '<not recognized>'}")
        if not local_transcript:
            raise RuntimeError("Vosk test failed: empty transcript")
    else:
        print("Vosk: disabled; using Gemini for speech recognition")

    bridge.notify({"action": "mirror.hideWeather"})
    time.sleep(1.0)
    bridge.notify({"action": "mirror.showWeather"})
    print("Qt socket: weather hide/show commands sent; verify the weather widget toggled")

    if not gemini.available:
        if args.skip_gemini:
            print("Gemini Live: skipped by request")
            return
        raise RuntimeError("Gemini Live test requires an API key")

    calls = []

    def execute_function(name, arguments):
        result = voice.execute_mirror_function(bridge, name, arguments)
        calls.append((name, dict(arguments), result))
        return result

    try:
        transcript, response_audio, _ = await gemini.ask(
            first_audio,
            execute_function,
        )
        print(f"Gemini turn 1: {transcript or '<no input transcript>'}")
        voice.play_audio(config, response_audio)
        if not calls:
            raise RuntimeError("Gemini function-call test failed: no tool call received")

        second_audio = record_clip(
            voice,
            config,
            "Speak: 'What did I just ask the mirror to do?'",
        )
        if not vad.is_speech(second_audio):
            raise RuntimeError("Second-turn microphone/VAD test failed")
        transcript, response_audio, _ = await gemini.ask(
            second_audio,
            execute_function,
        )
        print(f"Gemini turn 2: {transcript or '<no input transcript>'}")
        voice.play_audio(config, response_audio)
        print(f"Gemini function calls: {calls!r}")
        print("Gemini Live: persistent two-turn session passed")
    finally:
        await gemini.close()


def main():
    parser = argparse.ArgumentParser(description="Magic Mirror Raspberry Pi voice test")
    parser.add_argument("--config", default="/etc/magic-mirror/voice.json")
    parser.add_argument(
        "--skip-gemini",
        action="store_true",
        help="run only microphone, VAD, Vosk, and Qt integration checks",
    )
    parser.add_argument(
        "--skip-speaker",
        action="store_true",
        help="skip the 440 Hz speaker test tone",
    )
    args = parser.parse_args()
    try:
        asyncio.run(run(args))
    except Exception as error:
        print(f"VOICE TEST FAILED: {error}", file=sys.stderr, flush=True)
        raise SystemExit(1) from error
    print("VOICE TEST PASSED")


if __name__ == "__main__":
    main()
