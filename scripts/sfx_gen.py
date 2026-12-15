#!/usr/bin/env python3
"""Procedural SFX synthesizer for motion graphics (whoosh, pop, click, riser, sub_hit).

Usage:
  python3 scripts/sfx_gen.py whoosh out/whoosh.wav --duration 0.45
  python3 scripts/sfx_gen.py all assets/sfx/
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf


SR = 44100


def _normalize(wave: np.ndarray, peak: float = 0.85) -> np.ndarray:
    m = float(np.max(np.abs(wave)))
    if m > 1e-9:
        wave = wave * (peak / m)
    return wave.astype(np.float32)


def synth_whoosh(duration: float = 0.45) -> np.ndarray:
    n = int(duration * SR)
    t = np.linspace(0, duration, n, endpoint=False)
    rng = np.random.default_rng(42)
    noise = rng.normal(0.0, 1.0, n)
    # Moving simple low-pass smoothing + bell envelope
    env = np.sin(np.pi * (t / duration)) ** 1.6
    # Subtle tonal sweep underneath
    freq = np.linspace(140.0, 520.0, n)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    tone = 0.25 * np.sin(phase)
    # Smooth noise with 5-tap boxcar
    kernel = np.ones(7) / 7.0
    filtered = np.convolve(noise, kernel, mode="same")
    return _normalize((0.75 * filtered + tone) * env, peak=0.75)


def synth_pop(duration: float = 0.14) -> np.ndarray:
    n = int(duration * SR)
    t = np.linspace(0, duration, n, endpoint=False)
    freq = 680.0 * np.exp(-t * 18.0) + 190.0
    phase = 2 * np.pi * np.cumsum(freq) / SR
    env = np.exp(-t * 28.0) * np.minimum(1.0, t / 0.004)
    return _normalize(np.sin(phase) * env, peak=0.85)


def synth_click(duration: float = 0.06) -> np.ndarray:
    n = int(duration * SR)
    t = np.linspace(0, duration, n, endpoint=False)
    env = np.exp(-t * 75.0)
    sig = np.sin(2 * np.pi * 1650.0 * t) + 0.5 * np.sin(2 * np.pi * 3200.0 * t)
    return _normalize(sig * env, peak=0.8)


def synth_riser(duration: float = 1.2) -> np.ndarray:
    n = int(duration * SR)
    t = np.linspace(0, duration, n, endpoint=False)
    freq = np.linspace(120.0, 960.0, n)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    env = (t / duration) ** 1.8 * np.minimum(1.0, (duration - t) / 0.05)
    rng = np.random.default_rng(7)
    shimmer = 0.2 * rng.normal(0.0, 1.0, n)
    return _normalize((0.8 * np.sin(phase) + shimmer) * env, peak=0.75)


def synth_sub_hit(duration: float = 0.55) -> np.ndarray:
    n = int(duration * SR)
    t = np.linspace(0, duration, n, endpoint=False)
    freq = 120.0 * np.exp(-t * 8.0) + 42.0
    phase = 2 * np.pi * np.cumsum(freq) / SR
    env = np.exp(-t * 7.5) * np.minimum(1.0, t / 0.005)
    return _normalize(np.sin(phase) * env, peak=0.9)


GENERATORS = {
    "whoosh": synth_whoosh,
    "pop": synth_pop,
    "click": synth_click,
    "riser": synth_riser,
    "sub_hit": synth_sub_hit,
}


def generate_sfx(kind: str, out_path: Path, duration: float | None = None) -> list[str]:
    if kind == "all":
        out_path.mkdir(parents=True, exist_ok=True)
        written: list[str] = []
        for name, fn in GENERATORS.items():
            wav = fn() if duration is None else fn(duration)
            dest = out_path / f"{name}.wav"
            sf.write(str(dest), wav, SR)
            written.append(str(dest))
        return written

    if kind not in GENERATORS:
        raise ValueError(f"Unknown SFX type `{kind}`. Choose from: {', '.join(GENERATORS)} or `all`.")
    fn = GENERATORS[kind]
    wav = fn() if duration is None else fn(duration)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_path), wav, SR)
    return [str(out_path)]


def main() -> int:
    parser = argparse.ArgumentParser(description="Synthesize clean procedural SFX WAVs.")
    parser.add_argument("kind", choices=[*GENERATORS.keys(), "all"])
    parser.add_argument("output", type=Path, help="Output WAV path (or directory when kind=all)")
    parser.add_argument("--duration", type=float, default=None, help="Override duration in seconds")
    args = parser.parse_args()

    files = generate_sfx(args.kind, args.output, duration=args.duration)
    print(json.dumps({"generated": files}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
