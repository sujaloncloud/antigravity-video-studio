#!/usr/bin/env python3
"""Post-render QA script: inspect streams, audio loudness, and extract verification frames.

Usage:
  python3 scripts/check_render.py final.mp4 --out qa_out
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from analyze_video import analyze_audio_dynamics
from media_utils import ffprobe_json, summarize_probe
from pin_fetch import extract_storyboard


def check_render(video_path: Path, out_dir: Path, num_frames: int = 8) -> dict:
    """Verify video/audio integrity and write QA frames + contact sheet."""
    out_dir.mkdir(parents=True, exist_ok=True)
    probe = summarize_probe(ffprobe_json(video_path))
    audio_stats = analyze_audio_dynamics(video_path) if probe.get("has_audio") else None
    storyboard = extract_storyboard(video_path, out_dir, num_frames=num_frames)

    warnings: list[str] = []
    if not probe.get("has_video"):
        warnings.append("Missing video stream.")
    if not probe.get("has_audio"):
        warnings.append("No audio stream present (silent render).")
    if audio_stats and audio_stats.get("max_volume_db") is not None and audio_stats["max_volume_db"] < -45.0:
        warnings.append(f"Audio is near-silent (max_volume={audio_stats['max_volume_db']} dB).")

    report = {
        "video": str(video_path),
        "probe": probe,
        "audio_dynamics": audio_stats,
        "storyboard": storyboard,
        "warnings": warnings,
        "passed": len(warnings) == 0,
    }
    (out_dir / "qa_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify rendered MP4 streams, audio levels, and extract QA frames.")
    parser.add_argument("video", type=Path)
    parser.add_argument("--out", "-o", type=Path, default=Path("qa_output"))
    parser.add_argument("--frames", "-n", type=int, default=8)
    args = parser.parse_args()

    report = check_render(args.video, args.out, num_frames=args.frames)
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
