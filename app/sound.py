"""Locally generated sound effects - no downloads, no external files.

The first time a sound is needed the WAVs are synthesised into
`assets/sounds/` at three volume levels, then played asynchronously with the
built-in Windows `winsound` module.  On other systems sound is simply skipped.
"""

from __future__ import annotations

import math
import random
import struct
import wave

try:
    import winsound
except Exception:  # pragma: no cover - platform dependent
    winsound = None

from app.paths import ASSETS_DIR

SAMPLE_RATE = 22050
SOUND_DIR = ASSETS_DIR / "sounds"
VOLUME_GAIN = {"quiet": 0.30, "normal": 0.62, "loud": 0.95}

_ready = False


def _silence(ms: int) -> list[float]:
    return [0.0] * int(SAMPLE_RATE * ms / 1000)


def _tone(freq: float, ms: int, amp: float = 0.5, decay: float = 30.0,
          square: bool = False) -> list[float]:
    total = int(SAMPLE_RATE * ms / 1000)
    out: list[float] = []
    for i in range(total):
        t = i / SAMPLE_RATE
        env = math.exp(-t * decay) * min(1.0, t / 0.0015)
        wave_value = math.sin(2 * math.pi * freq * t)
        if square:
            wave_value = 1.0 if wave_value >= 0 else -1.0
        out.append(amp * env * wave_value)
    return out


def _noise(ms: int, amp: float = 0.4, decay: float = 60.0) -> list[float]:
    total = int(SAMPLE_RATE * ms / 1000)
    rng = random.Random(7)
    out: list[float] = []
    previous = 0.0
    for i in range(total):
        t = i / SAMPLE_RATE
        env = math.exp(-t * decay)
        value = rng.uniform(-1.0, 1.0)
        previous = previous * 0.55 + value * 0.45
        out.append(amp * env * previous)
    return out


def _mix(*tracks: tuple[int, list[float]]) -> list[float]:
    length = max(offset + len(samples) for offset, samples in tracks)
    out = [0.0] * length
    for offset, samples in tracks:
        for i, value in enumerate(samples):
            out[offset + i] += value
    return out


def _samples(event: str) -> list[float]:
    if event == "move":
        return _mix(
            (0, _tone(1150, 12, amp=0.35, decay=180)),
            (6, _tone(520, 34, amp=0.32, decay=70)),
        )
    if event == "capture":
        return _mix(
            (0, _noise(34, amp=0.55, decay=90)),
            (2, _tone(170, 75, amp=0.42, decay=38)),
        )
    if event == "castle":
        one = _tone(950, 16, amp=0.3, decay=120)
        return _mix((0, one), (70, list(one)))
    if event == "check":
        return _mix(
            (0, _tone(880, 85, amp=0.35, decay=16)),
            (80, _tone(1174, 150, amp=0.32, decay=12)),
        )
    if event == "promote":
        return _mix(
            (0, _tone(523, 80, amp=0.3, decay=14)),
            (70, _tone(659, 80, amp=0.3, decay=14)),
            (140, _tone(784, 160, amp=0.32, decay=10)),
        )
    if event == "illegal":
        return _tone(150, 130, amp=0.28, decay=12, square=True)
    if event == "start":
        return _mix(
            (0, _tone(523, 160, amp=0.22, decay=8)),
            (0, _tone(659, 160, amp=0.18, decay=8)),
        )
    if event == "gameover":
        return _mix(
            (0, _tone(392, 150, amp=0.26, decay=9)),
            (130, _tone(330, 150, amp=0.26, decay=9)),
            (260, _tone(262, 300, amp=0.28, decay=6)),
        )
    if event == "win":
        return _mix(
            (0, _tone(523, 110, amp=0.24, decay=12)),
            (95, _tone(659, 110, amp=0.24, decay=12)),
            (190, _tone(784, 110, amp=0.24, decay=12)),
            (285, _tone(1046, 260, amp=0.26, decay=7)),
        )
    if event == "lose":
        return _mix(
            (0, _tone(392, 130, amp=0.24, decay=10)),
            (115, _tone(311, 130, amp=0.24, decay=10)),
            (230, _tone(262, 300, amp=0.26, decay=6)),
        )
    if event == "lowtime":
        return _tone(1400, 45, amp=0.3, decay=60)
    if event == "correct":
        return _mix(
            (0, _tone(880, 90, amp=0.28, decay=16)),
            (80, _tone(1175, 150, amp=0.28, decay=12)),
        )
    if event in ("wrong", "error"):
        return _mix(
            (0, _tone(220, 90, amp=0.3, decay=18, square=True)),
            (80, _tone(170, 140, amp=0.3, decay=14, square=True)),
        )
    return _silence(10)


def _write(path, samples: list[float], gain: float) -> None:
    frames = bytearray()
    for value in samples:
        sample = max(-1.0, min(1.0, value * gain))
        frames += struct.pack("<h", int(sample * 32767))
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes(bytes(frames))


def ensure_generated() -> None:
    global _ready
    if _ready:
        return
    _ready = True
    try:
        SOUND_DIR.mkdir(parents=True, exist_ok=True)
        for event in (
            "move", "capture", "castle", "check", "promote", "illegal",
            "start", "gameover", "win", "lose", "lowtime", "correct", "wrong",
        ):
            samples = _samples(event)
            for volume, gain in VOLUME_GAIN.items():
                path = SOUND_DIR / f"{event}-{volume}.wav"
                if not path.exists():
                    _write(path, samples, gain)
    except Exception:
        pass


ALIASES = {
    "checkmate": "win",
    "correct": "correct",
    "wrong": "wrong",
    "error": "wrong",
}


def play(event: str, enabled: bool = True, volume: str = "normal") -> None:
    if not enabled or winsound is None:
        return
    event = ALIASES.get(event, event)
    volume = volume if volume in VOLUME_GAIN else "normal"
    ensure_generated()
    path = SOUND_DIR / f"{event}-{volume}.wav"
    if not path.exists():
        return
    try:
        winsound.PlaySound(
            str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
        )
    except Exception:
        pass
