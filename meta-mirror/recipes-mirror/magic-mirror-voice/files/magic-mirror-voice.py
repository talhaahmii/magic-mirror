#!/usr/bin/env python3
import argparse
import asyncio
from contextlib import ExitStack
from difflib import SequenceMatcher
import io
import json
import math
import re
import socket
import subprocess
import sys
import time
import wave
from pathlib import Path

import numpy as np
import sounddevice as sd
import webrtcvad
from google import genai
from google.genai import types
from numpy.lib.stride_tricks import sliding_window_view
from openwakeword.model import Model
from scipy.signal import firwin, resample_poly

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


def normalize_words(text):
    return re.findall(r"[\w']+", text.casefold())


def strip_wake_word(transcript, wake_word, aliases=None, min_similarity=0.75):
    # Speech recognizers often mishear the wake word ("hey travis", "a jarvis"),
    # so leading words are removed when they are close enough to a wake phrase.
    tokens = transcript.split()
    normalized = ["".join(normalize_words(token)) for token in tokens]
    wake_phrases = [
        " ".join(words)
        for words in (normalize_words(phrase) for phrase in (wake_word, *(aliases or ())))
        if words
    ]
    for _ in range(3):
        best_length = 0
        best_ratio = 0.0
        for phrase in wake_phrases:
            phrase_length = len(phrase.split())
            for length in range(max(1, phrase_length - 1), phrase_length + 2):
                if length > len(tokens):
                    break
                candidate = " ".join(word for word in normalized[:length] if word)
                ratio = SequenceMatcher(None, candidate, phrase).ratio()
                if ratio >= min_similarity and (
                    ratio > best_ratio or (ratio == best_ratio and length > best_length)
                ):
                    best_ratio = ratio
                    best_length = length
        if not best_length:
            break
        tokens = tokens[best_length:]
        normalized = normalized[best_length:]
    return " ".join(tokens).strip(" ,.!?")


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


PAUSE_PHRASES = frozenset((
    "pause",
    "pause it",
    "pause video",
    "pause the video",
    "pause music",
    "pause the music",
    "pause youtube",
    "stop",
    "stop music",
    "stop the music",
))
RESUME_PHRASES = frozenset((
    "play",
    "play it",
    "resume",
    "resume it",
    "continue",
    "unpause",
    "play video",
    "play the video",
    "play music",
    "play the music",
    "resume video",
    "resume the video",
    "resume music",
    "resume playback",
    "continue video",
    "continue the video",
))
CLOSE_PHRASES = frozenset((
    "close",
    "close video",
    "close the video",
    "close youtube",
    "exit video",
    "exit youtube",
    "stop video",
    "stop the video",
    "stop youtube",
    "back to mirror",
    "back to the mirror",
    "go back to mirror",
    "go back to the mirror",
))
WEATHER_PHRASES = (
    "hide weather",
    "hide the weather",
    "close weather",
    "close the weather",
    "remove weather",
    "show weather",
    "show the weather",
    "show me the weather",
    "open weather",
    "display weather",
    "display the weather",
)
LEADING_FILLERS = (
    "please",
    "can you",
    "could you",
    "would you",
    "will you",
    "jarvis",
    "okay",
    "ok",
    "now",
)
TRAILING_FILLERS = ("please", "now", "for me")
YOUTUBE_PLAY_PATTERNS = (
    r"(?:play|open|start|put on|watch|search for|search|find)\s+(?P<query>.+?)\s+(?:on|from|in|using)\s+youtube",
    r"(?:search|search on)\s+youtube\s+for\s+(?P<query>.+)",
    r"youtube\s+(?:play\s+|search\s+(?:for\s+)?)?(?P<query>.+)",
    r"(?:play|put on)\s+(?P<query>.+)",
)


def normalize_command_text(transcript):
    text = " ".join(normalize_words(transcript))
    changed = True
    while changed and text:
        changed = False
        for filler in LEADING_FILLERS:
            if text == filler or text.startswith(filler + " "):
                text = text[len(filler):].strip()
                changed = True
        for filler in TRAILING_FILLERS:
            if text.endswith(" " + filler):
                text = text[:-len(filler)].strip()
                changed = True
    return text


LOOSE_PLAY_WORDS = r"(?:play|player|played|plays|playing)"
PLAY_QUERY_PREFIXES = re.compile(
    r"^(?:(?:me|us)\s+)?(?:(?:a|the|some|this|that)\s+)?(?:(?:song|songs|video|music|track)\s+)?"
    r"(?:(?:called|named|of)\s+)?"
)


def loose_play_command(transcript):
    """Offline fallback for open-vocabulary titles that Vosk mis-segments.

    Finds a play-like word anywhere in the transcript (e.g. "hey dad with play
    a song faded" or "player ship of you") and uses the words after it.
    """
    text = normalize_command_text(transcript)
    matches = list(re.finditer(rf"(?<!\bthe )(?<!\ba )\b{LOOSE_PLAY_WORDS}\b\s+(?P<query>.+)", text))
    if not matches:
        return None
    query = matches[-1]["query"]
    query = re.sub(r"\s+(?:on|from|in)\s+youtube$", "", query)
    query = PLAY_QUERY_PREFIXES.sub("", query).strip()
    if not query or query in RESUME_PHRASES or query in ("video", "music", "it", "song"):
        return None
    return {"action": "youtube.play", "query": query}


def local_command(transcript):
    text = normalize_command_text(transcript)
    if not text:
        return None
    if text in PAUSE_PHRASES:
        return {"action": "youtube.pause"}
    if text in RESUME_PHRASES:
        return {"action": "youtube.resume"}
    if text in CLOSE_PHRASES:
        return {"action": "youtube.close"}

    words = set(text.split())
    if "weather" in words and "youtube" not in words:
        if words & {"hide", "close", "remove"}:
            return {"action": "mirror.hideWeather"}
        if words & {"show", "open", "display"}:
            return {"action": "mirror.showWeather"}
        return None

    for pattern in YOUTUBE_PLAY_PATTERNS:
        match = re.fullmatch(pattern, text)
        if match:
            query = re.sub(r"^(?:me|the video|a video of|the song)\s+", "", match["query"]).strip()
            if query and query not in RESUME_PHRASES and query not in ("video", "music", "it"):
                return {"action": "youtube.play", "query": query}
    return None


class LocalRecognizer:
    command_phrases = tuple(sorted(PAUSE_PHRASES | RESUME_PHRASES | CLOSE_PHRASES)) + WEATHER_PHRASES

    def __init__(self, config):
        self.model = None
        self.sample_rate = config["sampleRate"]
        self.wake_word = config.get("wakeWord", "")
        self.wake_aliases = tuple(config.get("wakeWordAliases", ()))
        model_path_text = str(config.get("localSttModelPath", "")).strip()
        if VoskModel is None or not model_path_text:
            return
        model_path = Path(model_path_text)
        if not model_path.is_dir():
            return
        self.model = VoskModel(str(model_path))
        self.unrestricted = KaldiRecognizer(self.model, self.sample_rate)
        wake_phrases = [
            " ".join(normalize_words(phrase))
            for phrase in (self.wake_word, *self.wake_aliases)
            if normalize_words(phrase)
        ]
        # The wake word is part of the captured audio, so it must be in the grammar
        # or the recognizer would force-fit it onto a command phrase.
        self.command = KaldiRecognizer(
            self.model,
            self.sample_rate,
            json.dumps(list(self.command_phrases) + wake_phrases + ["[unk]"]),
        )
        self.unrestricted.SetWords(False)
        self.command.SetWords(False)

    @property
    def available(self):
        return self.model is not None

    def strip_wake_word(self, transcript):
        return strip_wake_word(transcript, self.wake_word, self.wake_aliases)

    def recognize_with_grammar(self, audio, command=False):
        recognizer = self.command if command else self.unrestricted
        recognizer.AcceptWaveform(audio)
        result = json.loads(recognizer.FinalResult())
        recognizer.Reset()
        return result.get("text", "").strip()

    def recognize(self, audio):
        """Return the transcript with the wake word removed.

        The unrestricted transcript wins whenever it already maps to a command, so
        the grammar recognizer cannot turn e.g. "play <song> on YouTube" into
        "play video". The grammar result is only used when it is an exact command
        phrase with no unknown words after it.
        """
        unrestricted = self.strip_wake_word(self.recognize_with_grammar(audio))
        if local_command(unrestricted):
            return unrestricted

        constrained_words = self.recognize_with_grammar(audio, command=True).split()
        while constrained_words and constrained_words[0] == "[unk]":
            constrained_words.pop(0)
        constrained = self.strip_wake_word(" ".join(constrained_words))
        if (
            constrained
            and "[unk]" not in constrained.split()
            and constrained in self.command_phrases
        ):
            return constrained
        return unrestricted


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

    def disable(self, reason):
        self.api_key = None
        print(f"Gemini disabled: {reason}", file=sys.stderr, flush=True)

    def _live_config(self):
        mirror_tool = types.Tool(
            function_declarations=[
                types.FunctionDeclaration(
                    name="control_mirror",
                    description="Perform a supported Magic Mirror action.",
                    # Live models default to NON_BLOCKING tool calls; this service
                    # handles each turn synchronously and needs the model to wait.
                    behavior=types.Behavior.BLOCKING,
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
                ),
                language_code=self.config["languageCode"],
            ),
            tools=[mirror_tool],
            system_instruction=(
                "You are the concise voice assistant for a smart mirror named "
                f"{self.config.get('wakeWord', 'Jarvis')}. The user's audio may start "
                "with that wake phrase; ignore it. "
                "Use control_mirror when the user asks to play, pause, resume, or close "
                "a YouTube video, or show or hide the weather. For play requests, pass "
                "only the song or video title as the query. Maintain context across "
                f"turns and reply in {self.config['languageCode']}."
            ),
        )

    async def connect(self):
        if self.session is not None or not self.available:
            return
        # The Live API websocket only exists on v1beta; google-genai 3.x
        # defaults to v1, which fails with "HTTP 404".
        self.client_context = genai.Client(
            api_key=self.api_key,
            http_options=types.HttpOptions(
                api_version=self.config.get("geminiApiVersion", "v1beta")
            ),
        ).aio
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
            if self.turn_task.done():
                if not self.turn_task.cancelled():
                    error = self.turn_task.exception()
                    if error is not None:
                        print(f"Gemini receive failed: {error}", file=sys.stderr, flush=True)
            else:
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
                return (
                    "".join(transcript_parts).strip(),
                    bytes(response_audio),
                    tool_calls_executed,
                )

        raise ConnectionError("Gemini disconnected before the turn completed")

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
        await asyncio.wait_for(
            self.connect(), timeout=float(self.config.get("geminiResponseTimeoutSeconds", 20))
        )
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
        await asyncio.wait_for(
            self.session.send_realtime_input(
                audio=types.Blob(
                    data=audio,
                    mime_type=f"audio/pcm;rate={self.config['sampleRate']}",
                )
            ),
            timeout=float(self.config.get("geminiResponseTimeoutSeconds", 20)),
        )

    async def finish_turn(self):
        if self.session is None or self.turn_task is None:
            raise RuntimeError("No Gemini turn is active")
        timeout = float(self.config.get("geminiResponseTimeoutSeconds", 20))

        async def finish():
            await self.session.send_realtime_input(audio_stream_end=True)
            return await self.turn_task

        try:
            result = await asyncio.wait_for(finish(), timeout=timeout)
        except asyncio.TimeoutError as error:
            raise TimeoutError(f"Gemini response timed out after {timeout:g} seconds") from error
        self.turn_task = None
        return result

    async def ask(
        self,
        audio,
        execute_function,
        audio_callback=None,
        transcript_callback=None,
    ):
        # Idle Live sessions can be closed by the server; reconnect once if the
        # failure happens before any audio reached the model.
        chunk_bytes = max(2, int(self.config["sampleRate"]) // 10 * 2)
        for attempt in range(2):
            try:
                await self.begin_turn(
                    execute_function,
                    audio_callback,
                    transcript_callback,
                )
                for offset in range(0, len(audio), chunk_bytes):
                    await self.send_turn_audio(audio[offset:offset + chunk_bytes])
            except Exception as error:
                await self.close()
                if attempt:
                    raise
                print(f"Gemini send failed, reconnecting: {error}", file=sys.stderr, flush=True)
                continue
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


class StreamingResampler:
    """Anti-aliased polyphase resampler that keeps filter state between blocks.

    Resampling each block independently clicks at block edges, and
    audioop.ratecv has no low-pass filter, which aliases 48 kHz microphone
    noise into the 16 kHz band used by wake-word detection and Vosk.
    """

    def __init__(self, input_sample_rate, output_sample_rate):
        divisor = math.gcd(int(input_sample_rate), int(output_sample_rate))
        self.up = int(output_sample_rate) // divisor
        self.down = int(input_sample_rate) // divisor
        self.passthrough = self.up == self.down
        if self.passthrough:
            return
        max_rate = max(self.up, self.down)
        # Same filter design as scipy.signal.resample_poly.
        taps = firwin(2 * 10 * max_rate + 1, 1.0 / max_rate, window=("kaiser", 5.0))
        taps *= self.up
        self.phase_taps = math.ceil(len(taps) / self.up)
        padded = np.zeros(self.phase_taps * self.up)
        padded[:len(taps)] = taps
        self.phases = padded.reshape(self.phase_taps, self.up).T[:, ::-1].copy()
        self.reset()

    def reset(self):
        if self.passthrough:
            return
        self.history = np.zeros(self.phase_taps - 1)
        self.next_position = 0

    def process(self, samples):
        samples = np.asarray(samples, dtype=np.int16).reshape(-1)
        if self.passthrough:
            return samples.copy()
        buffer = np.concatenate((self.history, samples.astype(np.float64)))
        end = len(samples) * self.up
        positions = np.arange(self.next_position, end, self.down)
        if positions.size:
            windows = sliding_window_view(buffer, self.phase_taps)[positions // self.up]
            output = np.einsum("ij,ij->i", windows, self.phases[positions % self.up])
            self.next_position = int(positions[-1]) + self.down - end
        else:
            output = np.empty(0)
            self.next_position -= end
        self.history = buffer[len(buffer) - (self.phase_taps - 1):]
        return np.clip(np.rint(output), -32768, 32767).astype(np.int16)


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


def make_wake_acknowledgement():
    result = subprocess.run(
        ["espeak", "--stdout", "Yes?"],
        check=True,
        stdout=subprocess.PIPE,
        timeout=10,
    )
    with wave.open(io.BytesIO(result.stdout), "rb") as wav_file:
        if wav_file.getnchannels() != 1 or wav_file.getsampwidth() != 2:
            raise ValueError("Unexpected wake acknowledgement audio format")
        return wav_file.getframerate(), wav_file.readframes(wav_file.getnframes())


def play_wake_acknowledgement(config, acknowledgement):
    sample_rate, audio = acknowledgement
    output_rate = int(config.get("outputSampleRate", config["playbackSampleRate"]))
    samples = resample_audio(np.frombuffer(audio, dtype=np.int16), sample_rate, output_rate)
    sd.play(samples, samplerate=output_rate, device=config.get("outputDevice"), blocking=True)


def acknowledge_wake(config, bridge, stream, audio_reader, acknowledgement):
    stream.abort()
    bridge.notify({"action": "voice.transcript", "text": "Jarvis: Yes?"})
    play_wake_acknowledgement(config, acknowledgement)
    stream.start()
    audio_reader.reset()


def resolve_audio_device(selector, kind):
    if selector is None or isinstance(selector, int):
        return selector

    selector_text = str(selector).strip()
    if not selector_text:
        return None
    channel_key = "max_input_channels" if kind == "input" else "max_output_channels"
    matches = [
        (index, device)
        for index, device in enumerate(sd.query_devices())
        if device[channel_key] > 0
        and selector_text.casefold() in device["name"].casefold()
    ]
    if not matches:
        available = [
            device["name"]
            for device in sd.query_devices()
            if device[channel_key] > 0
        ]
        raise RuntimeError(
            f"No {kind} device matches {selector!r}; available devices: {available!r}"
        )

    index, device = matches[0]
    print(
        f"Selected {kind} device {index}: {device['name']}",
        file=sys.stderr,
        flush=True,
    )
    return index


def select_audio_sample_rate(config, kind):
    if kind == "input":
        configured_rate = int(config.get("inputSampleRate", config["sampleRate"]))
        check_settings = sd.check_input_settings
    else:
        configured_rate = int(config.get("outputSampleRate", config["playbackSampleRate"]))
        check_settings = sd.check_output_settings

    device_key = f"{kind}Device"
    device = resolve_audio_device(config.get(device_key), kind)
    config[device_key] = device
    candidates = [configured_rate]
    if device is not None:
        try:
            default_rate = int(sd.query_devices(device)["default_samplerate"])
            candidates.append(default_rate)
        except (KeyError, TypeError, ValueError, sd.PortAudioError):
            pass
    candidates.extend((16000, 44100, 48000))

    for sample_rate in dict.fromkeys(candidates):
        try:
            check_settings(device=device, channels=1, dtype="int16", samplerate=sample_rate)
            if sample_rate != configured_rate:
                print(
                    f"Using supported {kind} sample rate {sample_rate} Hz instead of {configured_rate} Hz",
                    file=sys.stderr,
                    flush=True,
                )
            return sample_rate
        except sd.PortAudioError:
            continue
    raise RuntimeError(f"No supported {kind} sample rate found for device {device!r}")


class ContinuousAudioReader:
    def __init__(self, config, stream):
        self.stream = stream
        self.input_sample_rate = int(config.get("inputSampleRate", config["sampleRate"]))
        self.output_sample_rate = int(config["sampleRate"])
        self.resampler = StreamingResampler(self.input_sample_rate, self.output_sample_rate)
        self.buffer = bytearray()

    def reset(self):
        """Drop buffered audio captured before the input stream was stopped."""
        self.resampler.reset()
        self.buffer.clear()

    def read(self, frames):
        required_bytes = frames * 2
        while len(self.buffer) < required_bytes:
            missing_samples = math.ceil((required_bytes - len(self.buffer)) / 2)
            input_frames = max(
                1,
                math.ceil(missing_samples * self.input_sample_rate / self.output_sample_rate),
            )
            audio, _ = self.stream.read(input_frames)
            self.buffer.extend(self.resampler.process(audio).tobytes())
        result = bytes(self.buffer[:required_bytes])
        del self.buffer[:required_bytes]
        return result


def wait_for_wake_word(config, wake_model, bridge, audio_reader):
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
        pcm = audio_reader.read(block_size)
        pre_roll.extend(pcm)
        if len(pre_roll) > pre_roll_bytes:
            del pre_roll[:-pre_roll_bytes]

        scores = wake_model.predict(np.frombuffer(pcm, dtype=np.int16))
        if max(scores.values(), default=0.0) >= config["threshold"]:
            wake_model.reset()
            return bytes(pre_roll)


async def capture_after_wake(
    config,
    audio_reader,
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
    pre_roll_vad_bytes = (
        int(float(config.get("preRollVadSeconds", 0.5)) * sample_rate) * 2
    )
    pre_roll_vad_audio = pre_roll[-pre_roll_vad_bytes:]
    speech_detected = bool(pre_roll_vad_audio) and vad.is_speech(pre_roll_vad_audio)
    if speech_detected:
        print("Speech detected in wake-word pre-roll", file=sys.stderr, flush=True)
    silence_duration = 0.0

    if initial_silence_seconds is None:
        initial_silence_seconds = float(config.get("initialSilenceSeconds", 2.5))
    if audio_callback is not None:
        await audio_callback(pre_roll)

    while recorded_frames < max_frames:
        frames_to_read = min(block_size, max_frames - recorded_frames)
        pcm = audio_reader.read(frames_to_read)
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


def trim_wake_word_audio(config, audio, pre_roll_bytes):
    """Drop most of the pre-roll, which contains the wake word itself.

    The small Vosk model mishears "hey jarvis" ("hey dad with", "their
    daughters"), and that garbage skews its language model for the words that
    follow. A short tail is kept in case the command started right away.
    """
    keep_bytes = int(float(config.get("localSttPreRollSeconds", 0.3)) * config["sampleRate"]) * 2
    drop_bytes = max(0, min(pre_roll_bytes, len(audio)) - keep_bytes)
    return audio[drop_bytes - drop_bytes % 2:]


def save_debug_audio(config, audio):
    if not audio:
        return
    samples = np.frombuffer(audio, dtype=np.int16).astype(np.float64)
    rms = math.sqrt(float(np.mean(samples * samples)))
    peak = int(np.max(np.abs(samples)))
    print(
        f"Local audio level: RMS={rms:.0f}, peak={peak}, samples={len(samples)}",
        file=sys.stderr,
        flush=True,
    )

    path = str(config.get("debugAudioPath", "")).strip()
    if not path:
        return
    try:
        with wave.open(path, "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(int(config["sampleRate"]))
            wav_file.writeframes(audio)
    except OSError as error:
        print(f"Cannot save debug audio to {path}: {error}", file=sys.stderr, flush=True)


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
    wake_acknowledgement = make_wake_acknowledgement()
    if not local_recognizer.available and not gemini.available:
        raise RuntimeError("Neither a local speech model nor a Gemini API key is available")
    print(
        f"Voice service: local STT={'on' if local_recognizer.available else 'off'}, "
        f"Gemini={'on' if gemini.available else 'off'} "
        f"({config.get('geminiModel')}, api {config.get('geminiApiVersion', 'v1beta')}), "
        f"local pre-roll {float(config.get('localSttPreRollSeconds', 0.3)):g}s",
        file=sys.stderr,
        flush=True,
    )

    sample_rate = int(config["sampleRate"])
    config["inputSampleRate"] = select_audio_sample_rate(config, "input")
    config["outputSampleRate"] = select_audio_sample_rate(config, "output")
    input_sample_rate = int(config["inputSampleRate"])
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
        audio_reader = ContinuousAudioReader(config, stream)
        while True:
            pre_roll = wait_for_wake_word(config, wake_model, bridge, audio_reader)
            is_follow_up = False

            while True:
                if not stream.active:
                    stream.start()
                    audio_reader.reset()
                bridge.notify({"action": "voice.active"})
                initial_silence = (
                    float(config.get("followUpSeconds", 5.0))
                    if is_follow_up
                    else None
                )
                local_play_fallback = None
                try:
                    if not is_follow_up:
                        acknowledge_wake(config, bridge, stream, audio_reader, wake_acknowledgement)
                        pre_roll = b""

                    def stream_transcript(kind, text):
                        speaker = "You" if kind == "input" else "Jarvis"
                        bridge.notify({
                            "action": "voice.transcript",
                            "text": f"{speaker}: {text}",
                        })

                    stream_gemini = gemini.available and not local_recognizer.available
                    output_sample_rate = int(
                        config.get("outputSampleRate", config["playbackSampleRate"])
                    )
                    with ExitStack() as output_stack:
                        output_stream = None
                        response_resampler = StreamingResampler(
                            int(config["playbackSampleRate"]),
                            output_sample_rate,
                        )

                        def stream_response_audio(chunk):
                            nonlocal output_stream
                            if output_stream is None:
                                output_stream = output_stack.enter_context(
                                    sd.OutputStream(
                                        samplerate=output_sample_rate,
                                        channels=1,
                                        dtype="int16",
                                        device=config.get("outputDevice"),
                                    )
                                )
                            output_stream.write(
                                response_resampler.process(np.frombuffer(chunk, dtype=np.int16))
                            )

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
                            audio_reader,
                            pre_roll,
                            vad,
                            initial_silence,
                            gemini.send_turn_audio if stream_gemini else None,
                        )
                        stream.abort()
                        local_audio = trim_wake_word_audio(config, audio, len(pre_roll))
                        pre_roll = b""
                        save_debug_audio(config, local_audio)

                        local_transcript = ""
                        command = None
                        if local_recognizer.available and (speech_detected or not is_follow_up):
                            local_transcript = local_recognizer.recognize(local_audio)
                            print(
                                f"Local transcript: {local_transcript or '<empty>'}",
                                file=sys.stderr,
                                flush=True,
                            )
                            command = local_command(local_transcript)
                            if command is None and not gemini.available:
                                command = loose_play_command(local_transcript)
                            if command and command["action"] == "youtube.play":
                                print(
                                    f"Local play query: {command['query']}",
                                    file=sys.stderr,
                                    flush=True,
                                )
                            if speech_detected or command:
                                bridge.notify({
                                    "action": "voice.transcript",
                                    "text": f"You: {local_transcript or 'No speech recognized'}",
                                })

                        if not speech_detected and not command:
                            if gemini.turn_task is not None:
                                await gemini.close()
                            if not is_follow_up:
                                bridge.notify({
                                    "action": "voice.error",
                                    "message": "No speech detected",
                                })
                            break

                        # Song titles are open vocabulary that the small Vosk model
                        # often mishears; Gemini's transcription is far more accurate.
                        if (
                            command
                            and command["action"] == "youtube.play"
                            and gemini.available
                            and config.get("preferGeminiForPlay", True)
                        ):
                            local_play_fallback = command
                            command = None

                        if command:
                            if gemini.turn_task is not None:
                                await gemini.close()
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
                        if transcript and not tool_calls_executed:
                            command = local_command(
                                strip_wake_word(
                                    transcript,
                                    config["wakeWord"],
                                    config.get("wakeWordAliases", ()),
                                )
                            ) or local_play_fallback
                            if command:
                                bridge.notify(command)
                        elif not tool_calls_executed and local_play_fallback:
                            bridge.notify(local_play_fallback)
                except Exception as error:
                    await gemini.close()
                    if "404" in str(error):
                        gemini.disable("configured model rejected by the Live API")
                    if stream.active:
                        stream.abort()
                    print(f"Gemini request failed: {error}", file=sys.stderr, flush=True)
                    if local_play_fallback:
                        bridge.notify(local_play_fallback)
                        bridge.notify({
                            "action": "voice.transcript",
                            "text": f"Jarvis: {local_command_response(local_play_fallback)}",
                        })
                    else:
                        bridge.notify({"action": "voice.error", "message": str(error)})
                    break

                is_follow_up = True
                if float(config.get("followUpSeconds", 5.0)) <= 0.0:
                    break

            if gemini.available:
                await gemini.close()
            if not stream.active:
                stream.start()
            audio_reader.reset()
            wake_model.reset()
            bridge.notify({"action": "voice.ready", "wakeWord": config["wakeWord"]})


def main():
    args = parse_args()
    config = load_config(args.config)
    asyncio.run(run(config))


if __name__ == "__main__":
    main()
