import asyncio
import importlib.util
from importlib.machinery import SourceFileLoader
from pathlib import Path
import sys
import types
import unittest
from unittest import mock


VOICE_PROGRAM = Path(__file__).parents[1] / "files" / "magic-mirror-voice.py"


def load_voice_module():
    sounddevice = types.ModuleType("sounddevice")
    sounddevice.PortAudioError = RuntimeError
    webrtcvad = types.ModuleType("webrtcvad")
    google = types.ModuleType("google")
    google_genai = types.ModuleType("google.genai")
    google_types = types.ModuleType("google.genai.types")
    openwakeword = types.ModuleType("openwakeword")
    openwakeword_model = types.ModuleType("openwakeword.model")
    openwakeword_model.Model = object
    google_genai.types = google_types
    google.genai = google_genai
    modules = {
        "sounddevice": sounddevice,
        "webrtcvad": webrtcvad,
        "google": google,
        "google.genai": google_genai,
        "google.genai.types": google_types,
        "openwakeword": openwakeword,
        "openwakeword.model": openwakeword_model,
    }
    loader = SourceFileLoader("magic_mirror_voice_capture_test", str(VOICE_PROGRAM))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    with mock.patch.dict(sys.modules, modules):
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


voice = load_voice_module()


def pcm(sample=1000, frames=320):
    return sample.to_bytes(2, "little", signed=True) * frames


class FakeReader:
    def __init__(self, blocks):
        self.blocks = iter(blocks)
        self.read_count = 0

    def read(self, _frames):
        self.read_count += 1
        try:
            return next(self.blocks)
        except StopIteration:
            raise AssertionError("capture read past the configured maximum")


class AlwaysVad:
    def __init__(self, result):
        self.result = result

    def is_speech(self, _audio):
        return self.result


class TrailingSpeechVad:
    def __init__(self, speech_audio):
        self.speech_audio = speech_audio

    def is_speech(self, audio):
        return audio.endswith(self.speech_audio)


class NonzeroVad:
    def is_speech(self, audio):
        return any(audio)


class CaptureTests(unittest.TestCase):
    def config(self, **updates):
        config = {
            "sampleRate": 16000,
            "audioBlockSize": 320,
            "maxRecordSeconds": 0.1,
            "initialSilenceSeconds": 0.1,
            "silenceSeconds": 0.04,
            "preRollVadSeconds": 0.04,
        }
        config.update(updates)
        return config

    def capture(self, config, reader, pre_roll, vad):
        return asyncio.run(voice.capture_after_wake(config, reader, pre_roll, vad))

    def test_command_in_pre_roll_counts_as_speech(self):
        speech = pcm(frames=320)
        audio, detected = self.capture(
            self.config(maxRecordSeconds=0.06, silenceSeconds=0.02),
            FakeReader([pcm(sample=0, frames=320)]),
            speech,
            TrailingSpeechVad(speech),
        )

        self.assertTrue(detected)
        self.assertEqual(len(audio), len(speech) * 2)

    def test_silence_after_speech_ends_at_threshold(self):
        reader = FakeReader([
            pcm(frames=320),
            pcm(sample=0, frames=320),
            pcm(sample=0, frames=320),
        ])
        audio, detected = self.capture(
            self.config(maxRecordSeconds=0.1, silenceSeconds=0.04),
            reader,
            b"",
            NonzeroVad(),
        )

        self.assertTrue(detected)
        self.assertEqual(len(audio), 1920)

    def test_silence_limit_stops_without_speech(self):
        reader = FakeReader([pcm(sample=0, frames=320)] * 5)
        audio, detected = self.capture(
            self.config(maxRecordSeconds=0.2, initialSilenceSeconds=0.04),
            reader,
            b"",
            AlwaysVad(False),
        )

        self.assertFalse(detected)
        self.assertEqual(len(audio), 1280)
        self.assertLess(reader.read_count, 5)

    def test_maximum_duration_is_never_exceeded(self):
        reader = FakeReader([pcm(frames=320)] * 5)
        audio, detected = self.capture(
            self.config(maxRecordSeconds=0.06, silenceSeconds=1.0),
            reader,
            b"",
            AlwaysVad(True),
        )

        self.assertTrue(detected)
        self.assertEqual(len(audio), 1920)
        self.assertEqual(reader.read_count, 3)

    def test_wake_word_returns_only_bounded_pre_roll(self):
        class WakeModel:
            def __init__(self):
                self.calls = 0

            def predict(self, _audio):
                self.calls += 1
                return {"wake": 0.2 if self.calls == 1 else 0.9}

            def reset(self):
                pass

        class Bridge:
            def __init__(self):
                self.messages = []

            def notify(self, message):
                self.messages.append(message)

        reader = FakeReader([
            pcm(sample=111, frames=320),
            pcm(sample=222, frames=320),
        ])
        bridge = Bridge()
        pre_roll = voice.wait_for_wake_word(
            {
                "sampleRate": 16000,
                "audioBlockSize": 320,
                "preRollSeconds": 0.02,
                "threshold": 0.5,
                "wakeWord": "Hey Jarvis",
            },
            WakeModel(),
            bridge,
            reader,
        )

        self.assertEqual(pre_roll, pcm(sample=222, frames=320))
        self.assertTrue(bridge.messages)


class ConversationTests(unittest.IsolatedAsyncioTestCase):
    async def test_unfinished_gemini_turn_times_out_and_can_be_closed(self):
        class Session:
            async def send_realtime_input(self, **_kwargs):
                pass

            async def receive(self):
                await asyncio.Event().wait()
                yield None

        conversation = voice.GeminiConversation({
            "geminiApiKeyFile": "",
            "geminiResponseTimeoutSeconds": 0.01,
        })
        conversation.session = Session()
        conversation.turn_task = asyncio.create_task(
            conversation._receive_turn(None, None, None)
        )

        with self.assertRaisesRegex(TimeoutError, "Gemini.*timed out"):
            await conversation.finish_turn()
        await conversation.close()
        self.assertIsNone(conversation.turn_task)

    async def test_incomplete_gemini_turn_is_an_error(self):
        class Session:
            async def receive(self):
                if False:
                    yield None

        conversation = voice.GeminiConversation({"geminiApiKeyFile": ""})
        conversation.session = Session()
        with self.assertRaisesRegex(ConnectionError, "turn completed"):
            await conversation._receive_turn(None, None, None)

    async def test_close_cleans_up_failed_receive_task(self):
        async def fail():
            raise ConnectionError("disconnected")

        conversation = voice.GeminiConversation({"geminiApiKeyFile": ""})
        conversation.turn_task = asyncio.create_task(fail())
        await asyncio.sleep(0)
        await conversation.close()
        self.assertIsNone(conversation.turn_task)


class WakeAcknowledgementTests(unittest.TestCase):
    def test_acknowledgement_precedes_fresh_capture(self):
        events = []
        stream = mock.Mock()
        reader = mock.Mock()
        bridge = mock.Mock()
        stream.abort.side_effect = lambda: events.append("stop")
        stream.start.side_effect = lambda: events.append("start")
        reader.reset.side_effect = lambda: events.append("reset")
        bridge.notify.side_effect = lambda message: events.append(message["text"])
        with mock.patch.object(voice, "play_wake_acknowledgement",
                               side_effect=lambda *_: events.append("speak")):
            voice.acknowledge_wake({}, bridge, stream, reader, b"audio")
        self.assertEqual(events, ["stop", "Jarvis: Yes?", "speak", "start", "reset"])


if __name__ == "__main__":
    unittest.main()
