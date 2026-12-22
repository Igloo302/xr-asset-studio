#!/usr/bin/env python3
"""Synthesize four biome bed/tap OGG pairs (procedural, not field recordings)."""

from __future__ import annotations

import math
import os
import re
import struct
import subprocess
import wave
from typing import Callable, Dict, List, Tuple

ROOT = os.path.join(os.path.dirname(__file__), "..")
ASSETS = os.path.join(ROOT, "app", "src", "main", "assets", "artifacts")
SR = 44100

SynthFn = Callable[[int], List[float]]

BIOME_FILES: Dict[str, Tuple[str, str]] = {
    "grassland": ("grassland_wind_bed.ogg", "grassland_chime_tap.ogg"),
    "rainforest": ("rainforest_rain_bed.ogg", "rainforest_frog_tap.ogg"),
    "alpine": ("alpine_wind_bed.ogg", "alpine_chime_tap.ogg"),
    "glacier": ("glacier_wind_bed.ogg", "glacier_chime_tap.ogg"),
}


def _tone(freq: float, t: float, amp: float, decay: float = 6.0) -> float:
    env = math.exp(-decay * t)
    return amp * env * math.sin(2.0 * math.pi * freq * t)


def _noise(t: float, amp: float) -> float:
    return amp * math.sin(t * 43758.5453) * math.sin(t * 12345.6789)


def _render(samples: List[float]) -> bytes:
    peak = max(0.001, max(abs(s) for s in samples))
    raw = bytearray()
    for s in samples:
        v = int(max(-1.0, min(1.0, s / peak)) * 32767)
        raw.extend(struct.pack("<h", v))
    return bytes(raw)


def _wav_to_ogg(wav_path: str, ogg_path: str) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", wav_path, "-c:a", "libopus", "-b:a", "64k", ogg_path],
        check=True,
    )


def _write_ogg(samples: List[float], ogg_path: str) -> None:
    os.makedirs(os.path.dirname(ogg_path), exist_ok=True)
    wav_path = ogg_path + ".wav"
    with wave.open(wav_path, "wb") as wh:
        wh.setnchannels(1)
        wh.setsampwidth(2)
        wh.setframerate(SR)
        wh.writeframes(_render(samples))
    try:
        _wav_to_ogg(wav_path, ogg_path)
    finally:
        if os.path.isfile(wav_path):
            os.remove(wav_path)


def synth_grassland_bed(n: int) -> List[float]:
    return [
        0.06 * math.sin(2 * math.pi * 0.18 * (i / SR)) + 0.04 * _noise(i / SR, 1.0)
        for i in range(n)
    ]


def synth_grassland_tap(n: int) -> List[float]:
    out: List[float] = []
    for i in range(n):
        t = i / SR
        s = sum(_tone(f, t, 0.18, decay=8.0) for f in (880.0, 1320.0, 1760.0))
        out.append(s)
    return out


def synth_rainforest_bed(n: int) -> List[float]:
    out: List[float] = []
    for i in range(n):
        t = i / SR
        drop = 0.0
        if int(t * 7.0) % 5 == 0 and (i % 137) < 3:
            drop = _tone(2400.0, (i % 137) / SR, 0.25, decay=22.0)
        out.append(0.03 * _noise(t, 1.0) + drop)
    return out


def synth_rainforest_tap(n: int) -> List[float]:
    out: List[float] = []
    for i in range(n):
        t = i / SR
        croak = _tone(180.0, t, 0.35, 9.0) + _tone(360.0, t, 0.12, 12.0)
        out.append(croak * (1.0 if t < 0.35 else 0.0))
    return out


def synth_alpine_bed(n: int) -> List[float]:
    return [
        0.035 * math.sin(2 * math.pi * 0.11 * (i / SR)) + 0.02 * _noise(i / SR, 1.0)
        for i in range(n)
    ]


def synth_alpine_tap(n: int) -> List[float]:
    out: List[float] = []
    for i in range(n):
        t = i / SR
        s = _tone(520.0, t, 0.22, 14.0) + _tone(780.0, t, 0.08, 18.0)
        out.append(s)
    return out


def synth_glacier_bed(n: int) -> List[float]:
    out: List[float] = []
    for i in range(n):
        t = i / SR
        crack = 0.0
        if int(t * 3.1) % 11 == 0 and (i % 97) < 2:
            crack = _tone(90.0, (i % 97) / SR, 0.2, 25.0)
        out.append(0.025 * _noise(t, 1.0) + crack)
    return out


def synth_glacier_tap(n: int) -> List[float]:
    out: List[float] = []
    for i in range(n):
        t = i / SR
        s = _tone(640.0, t, 0.16, 10.0) + _tone(960.0, t, 0.1, 14.0)
        out.append(s)
    return out


SYNTH: Dict[str, Tuple[SynthFn, float]] = {
    "grassland_wind_bed.ogg": (synth_grassland_bed, 2.8),
    "grassland_chime_tap.ogg": (synth_grassland_tap, 0.45),
    "rainforest_rain_bed.ogg": (synth_rainforest_bed, 3.2),
    "rainforest_frog_tap.ogg": (synth_rainforest_tap, 0.40),
    "alpine_wind_bed.ogg": (synth_alpine_bed, 3.0),
    "alpine_chime_tap.ogg": (synth_alpine_tap, 0.35),
    "glacier_wind_bed.ogg": (synth_glacier_bed, 3.4),
    "glacier_chime_tap.ogg": (synth_glacier_tap, 0.38),
}


def _biome_from_bundle(dir_name: str) -> str:
    m = re.match(r"nature(?:_voxel)?_(grassland|rainforest|alpine|glacier)_scene", dir_name)
    if not m:
        raise ValueError(dir_name)
    return m.group(1)


def bundle_dirs() -> List[str]:
    dirs: List[str] = []
    for name in os.listdir(ASSETS):
        if name.startswith("nature") and name.endswith("_scene"):
            dirs.append(os.path.join(ASSETS, name))
    return sorted(dirs)


def main() -> None:
    allowed = set(SYNTH.keys())
    for bundle in bundle_dirs():
        biome = _biome_from_bundle(os.path.basename(bundle))
        bed_name, tap_name = BIOME_FILES[biome]
        audio_dir = os.path.join(bundle, "audio")
        os.makedirs(audio_dir, exist_ok=True)
        for fname in (bed_name, tap_name):
            fn, seconds = SYNTH[fname]
            _write_ogg(fn(int(SR * seconds)), os.path.join(audio_dir, fname))
        for extra in os.listdir(audio_dir):
            if extra.endswith(".ogg") and extra not in allowed:
                continue
            if extra.endswith(".ogg") and extra not in (bed_name, tap_name):
                os.remove(os.path.join(audio_dir, extra))
        print(f"audio -> {bundle} ({bed_name}, {tap_name})")


if __name__ == "__main__":
    main()