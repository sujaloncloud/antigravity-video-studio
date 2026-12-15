#!/usr/bin/env python3
"""Extract transcript + word/segment timestamps using faster-whisper (if installed) or ffmpeg VAD timing.

Usage:
  python3 scripts/transcribe_audio.py projects/my_pin/audio.wav --out projects/my_pin/transcript.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from analyze_video import analyze_audio_dynamics
from media_utils import ffprobe_json, summarize_probe


def transcribe_with_faster_whisper(audio_path: Path, model_size: str = "base") -> dict[str, Any]:
    from faster_whisper import WhisperModel

    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments_iter, info = model.transcribe(str(audio_path), word_timestamps=True)
    segments = []
    full_text_parts = []
    for seg in segments_iter:
        words = [
            {
                "word": w.word.strip(),
                "start": round(w.start, 3),
                "end": round(w.end, 3),
            }
            for w in (seg.words or [])
        ]
        segments.append(
            {
                "start": round(seg.start, 3),
                "end": round(seg.end, 3),
                "text": seg.text.strip(),
                "words": words,
            }
        )
        full_text_parts.append(seg.text.strip())

    return {
        "engine": "faster-whisper",
        "language": info.language,
        "duration_sec": round(info.duration, 3),
        "text": " ".join(full_text_parts).strip(),
        "segments": segments,
    }


def fallback_speech_segments(audio_path: Path) -> dict[str, Any]:
    """Compute active non-silent timing windows via ffmpeg when faster-whisper is not installed."""
    probe = summarize_probe(ffprobe_json(audio_path))
    duration = probe.get("duration_sec") or 0.0
    dynamics = analyze_audio_dynamics(audio_path)
    silences = dynamics.get("silences", [])

    active_windows = []
    cursor = 0.0
    for s in silences:
        if s["start"] > cursor + 0.05:
            active_windows.append({"start": round(cursor, 3), "end": round(s["start"], 3)})
        cursor = max(cursor, s["end"])
    if duration > cursor + 0.05:
        active_windows.append({"start": round(cursor, 3), "end": round(duration, 3)})

    return {
        "engine": "ffmpeg-vad-fallback",
        "note": "Install `requirements-ml.txt` (`faster-whisper`) for full word-level text transcription.",
        "duration_sec": duration,
        "text": None,
        "active_audio_windows": active_windows,
        "audio_dynamics": dynamics,
    }


def transcribe_audio(audio_path: Path, model_size: str = "base", out_json: Path | None = None) -> dict[str, Any]:
    try:
        report = transcribe_with_faster_whisper(audio_path, model_size=model_size)
    except ImportError:
        report = fallback_speech_segments(audio_path)

    if out_json:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Transcribe audio with timestamps (or extract speech windows).")
    parser.add_argument("audio", type=Path)
    parser.add_argument("--model", default="base", help="Whisper model size (tiny/base/small/medium)")
    parser.add_argument("--out", "-o", type=Path, default=None)
    args = parser.parse_args()

    res = transcribe_audio(args.audio, model_size=args.model, out_json=args.out)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
