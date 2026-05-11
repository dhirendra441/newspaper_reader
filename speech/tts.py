import base64
import json
import os
import threading
import subprocess
import sys
import time

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

_speaking_event = threading.Event()
_process_lock = threading.Lock()
_current_process = None
_current_settings = {
    "voice": "",
    "rate": 0,
    "volume": 100,
    "backend": "edge-tts",
}
_voice_cache = None
DEFAULT_SPEECH_TIMEOUT_SECONDS = 45
PLAYBACK_START_SIGNAL = "__AI_NEWSPAPER_TTS_PLAYBACK_START__"
WORD_BOUNDARY_SIGNAL = "__AI_NEWSPAPER_TTS_WORD_BOUNDARIES__"
EDGE_VOICES = [
    "en-IN-NeerjaNeural",
    "en-IN-PrabhatNeural",
    "en-US-AriaNeural",
    "en-US-GuyNeural",
    "hi-IN-SwaraNeural",
    "hi-IN-MadhurNeural",
]


def _clamp_rate(rate: int) -> int:
    return max(-5, min(5, int(rate)))


def _clamp_volume(volume: int) -> int:
    return max(0, min(100, int(volume)))


def _encode_text(value: str) -> str:
    return base64.b64encode(value.encode("utf-8")).decode("ascii")


def _module_available(module_name: str) -> bool:
    try:
        __import__(module_name)
        return True
    except Exception:
        return False


def _edge_rate(rate: int) -> str:
    percent = _clamp_rate(rate) * 10
    return f"{percent:+d}%"


def _spawn_edge_tts_process(text: str, voice: str, rate: int, volume: int):
    text64 = _encode_text(text)
    voice64 = _encode_text(voice or EDGE_VOICES[0])
    rate64 = _encode_text(_edge_rate(rate))
    code = f"""
import asyncio
import base64
import json
import os
import pathlib
import tempfile
import time

import edge_tts
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
import pygame

text = base64.b64decode('{text64}').decode('utf-8')
voice = base64.b64decode('{voice64}').decode('utf-8')
rate = base64.b64decode('{rate64}').decode('utf-8')
audio_path = pathlib.Path(tempfile.gettempdir()) / 'ai_newspaper_assistant_tts.mp3'

async def main():
    communicate = edge_tts.Communicate(
        text,
        voice=voice,
        rate=rate,
        volume='+0%',
        boundary='WordBoundary',
    )
    boundaries = []
    with open(audio_path, 'wb') as audio_file:
        async for chunk in communicate.stream():
            if chunk['type'] == 'audio':
                audio_file.write(chunk['data'])
            elif chunk['type'] == 'WordBoundary':
                boundaries.append({{
                    'start': chunk['offset'] / 10000000,
                    'duration': chunk['duration'] / 10000000,
                    'text': chunk.get('text', ''),
                }})
    return boundaries

word_boundaries = asyncio.run(main())
pygame.mixer.init()
try:
    pygame.mixer.music.load(str(audio_path))
    try:
        audio_duration = pygame.mixer.Sound(str(audio_path)).get_length()
    except Exception:
        audio_duration = 0
    boundaries_json = json.dumps(word_boundaries, ensure_ascii=False)
    boundaries64 = base64.b64encode(boundaries_json.encode('utf-8')).decode('ascii')
    print('{WORD_BOUNDARY_SIGNAL}:' + boundaries64, flush=True)
    pygame.mixer.music.play()
    print('{PLAYBACK_START_SIGNAL}:' + str(audio_duration), flush=True)
    while pygame.mixer.music.get_busy():
        time.sleep(0.1)
finally:
    pygame.mixer.quit()
    try:
        audio_path.unlink()
    except OSError:
        pass
"""
    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.Popen(
        [sys.executable, "-c", code],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        bufsize=1,
        creationflags=creation_flags,
    )


def _spawn_windows_speech_process(text: str, voice: str, rate: int, volume: int):
    text64 = _encode_text(text)
    voice64 = _encode_text(voice or "")
    voice_block = (
        f"$voiceBytes = [Convert]::FromBase64String('{voice64}');"
        "$voiceName = [Text.Encoding]::UTF8.GetString($voiceBytes);"
        "if ($voiceName) { $synth.SelectVoice($voiceName) };"
    )

    script = (
        "$ErrorActionPreference = 'Stop';"
        "Add-Type -AssemblyName System.Speech;"
        "$textBytes = [Convert]::FromBase64String('{text64}');"
        "$text = [Text.Encoding]::UTF8.GetString($textBytes);"
        "$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        "$synth.Rate = {rate};"
        "$synth.Volume = {volume};"
        "{voice_block}"
        "Write-Output '{signal}';"
        "$synth.Speak($text);"
    ).format(
        text64=text64,
        rate=rate,
        volume=volume,
        voice_block=voice_block,
        signal=PLAYBACK_START_SIGNAL,
    )

    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.Popen(
        ["powershell.exe", "-NoProfile", "-Command", script],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        bufsize=1,
        creationflags=creation_flags,
    )


def _spawn_process(text: str, voice: str, rate: int, volume: int):
    if _module_available("edge_tts") and _module_available("pygame"):
        return _spawn_edge_tts_process(text, voice or EDGE_VOICES[0], rate, volume)
    if sys.platform.startswith("win"):
        _current_settings["backend"] = "windows-speech"
        return _spawn_windows_speech_process(text, voice, rate, volume)
    raise RuntimeError("No supported speech backend is configured for this platform.")


def _estimate_timeout_seconds(text: str) -> int:
    # Windows SAPI can occasionally hang on a broken voice device; this keeps
    # the UI from freezing forever while still allowing long article chunks.
    estimated = max(8, int(len(text) / 12) + 5)
    return min(DEFAULT_SPEECH_TIMEOUT_SECONDS, estimated)


def _wait_for_playback_signal(
    process,
    wait_seconds: float = 10.0,
) -> tuple[bool, float | None, list[dict]]:
    if process.stdout is None:
        return False, None, []

    marker_seen = threading.Event()
    marker_duration = {"value": None}
    word_boundaries = {"value": []}

    def _read_output():
        try:
            for line in process.stdout:
                if WORD_BOUNDARY_SIGNAL in line:
                    _prefix, _separator, boundaries64 = line.strip().partition(":")
                    try:
                        decoded = base64.b64decode(boundaries64).decode("utf-8")
                        word_boundaries["value"] = json.loads(decoded)
                    except Exception:
                        word_boundaries["value"] = []
                    continue

                if PLAYBACK_START_SIGNAL in line:
                    _prefix, _separator, duration_text = line.strip().partition(":")
                    try:
                        marker_duration["value"] = float(duration_text)
                    except ValueError:
                        marker_duration["value"] = None
                    marker_seen.set()
                    return
        except Exception:
            return

    reader = threading.Thread(target=_read_output, daemon=True)
    reader.start()

    deadline = time.monotonic() + wait_seconds
    while time.monotonic() < deadline:
        if marker_seen.wait(timeout=0.05):
            return True, marker_duration["value"], word_boundaries["value"]
        if process.poll() is not None:
            return marker_seen.is_set(), marker_duration["value"], word_boundaries["value"]

    return marker_seen.is_set(), marker_duration["value"], word_boundaries["value"]


def is_currently_speaking() -> bool:
    return _speaking_event.is_set()


def get_available_voices() -> list[str]:
    global _voice_cache
    if _voice_cache is not None:
        return list(_voice_cache)

    if _module_available("edge_tts"):
        _voice_cache = EDGE_VOICES
        if not _current_settings["voice"]:
            _current_settings["voice"] = EDGE_VOICES[0]
        _current_settings["backend"] = "edge-tts"
        return list(_voice_cache)

    if not sys.platform.startswith("win"):
        _voice_cache = []
        return []

    command = (
        "Add-Type -AssemblyName System.Speech; "
        "$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$synth.GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Name }"
    )

    try:
        creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            check=True,
            creationflags=creation_flags,
        )
        voices = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    except Exception:
        voices = []

    preferred = [
        "Microsoft Zira Desktop",
        "Microsoft Hazel Desktop",
        "Microsoft David Desktop",
    ]
    ordered = [voice for voice in preferred if voice in voices]
    ordered.extend(voice for voice in voices if voice not in ordered)
    _voice_cache = ordered
    if ordered and not _current_settings["voice"]:
        _current_settings["voice"] = ordered[0]
    return list(ordered)


def get_speech_settings() -> dict:
    voices = get_available_voices()
    settings = dict(_current_settings)
    settings["voices"] = voices
    return settings


def set_speech_rate(rate: int):
    _current_settings["rate"] = _clamp_rate(rate)


def set_speech_voice(voice: str):
    available = get_available_voices()
    if voice and available and voice in available:
        _current_settings["voice"] = voice
    elif not voice:
        _current_settings["voice"] = available[0] if available else ""


def set_speech_volume(volume: int):
    _current_settings["volume"] = _clamp_volume(volume)


def stop_speaking() -> bool:
    global _current_process
    with _process_lock:
        process = _current_process

    if process is None:
        return False

    if process.poll() is None:
        try:
            process.terminate()
            process.wait(timeout=2)
        except Exception:
            try:
                process.kill()
            except Exception:
                pass
    return True


def speak(
    text,
    interrupt: bool = False,
    rate: int | None = None,
    voice: str | None = None,
    timeout_seconds: int | None = None,
    on_playback_start=None,
):
    global _current_process

    if not text:
        return True

    print("SPEAK:", text)
    if interrupt:
        stop_speaking()

    chosen_voice = voice if voice is not None else _current_settings["voice"]
    if not chosen_voice:
        available = get_available_voices()
        if available:
            chosen_voice = available[0]
            _current_settings["voice"] = chosen_voice

    chosen_rate = _clamp_rate(_current_settings["rate"] if rate is None else rate)
    chosen_volume = _clamp_volume(_current_settings["volume"])

    try:
        process = _spawn_process(str(text), chosen_voice, chosen_rate, chosen_volume)
    except Exception as exc:
        print("TTS ERROR:", exc)
        _speaking_event.clear()
        return False

    with _process_lock:
        _current_process = process

    playback_started = False

    def mark_playback_started(
        playback_duration_seconds: float | None = None,
        word_boundaries: list[dict] | None = None,
    ):
        nonlocal playback_started
        if playback_started:
            return
        playback_started = True
        _speaking_event.set()
        if on_playback_start is not None:
            try:
                on_playback_start(playback_duration_seconds, word_boundaries or [])
            except TypeError:
                try:
                    on_playback_start(playback_duration_seconds)
                except TypeError:
                    on_playback_start()
            except Exception as exc:
                print("TTS CALLBACK ERROR:", exc)

    marker_seen, playback_duration_seconds, word_boundaries = _wait_for_playback_signal(process)
    if marker_seen:
        mark_playback_started(playback_duration_seconds, word_boundaries)
    elif process.poll() is None:
        # Fallback for any backend that cannot emit a marker: start tracking
        # once generation has had a chance to begin instead of failing silently.
        mark_playback_started()

    completed = False
    try:
        return_code = process.wait(timeout=timeout_seconds or _estimate_timeout_seconds(str(text)))
        completed = return_code == 0
    except subprocess.TimeoutExpired:
        print("TTS ERROR: speech process timed out")
        try:
            process.terminate()
            process.wait(timeout=2)
        except Exception:
            try:
                process.kill()
            except Exception:
                pass
        completed = False
    finally:
        with _process_lock:
            if _current_process is process:
                _current_process = None
                _speaking_event.clear()

    return completed


def change_speech_rate(delta: int) -> int:
    updated = _clamp_rate(_current_settings["rate"] + delta)
    _current_settings["rate"] = updated
    return updated


is_speaking = False
