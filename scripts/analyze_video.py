#!/usr/bin/env python3
"""Analyze any local video: streams, scene cuts, color palette, storyboard frames, and audio loudness/silences.

Usage:
  python3 scripts/analyze_video.py path/to/video.mp4 --out projects/my_study
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from media_utils import ffprobe_json, find_binary, run_cmd, summarize_probe


def detect_scene_cuts(video_path: Path, threshold: float = 0.3) -> list[float]:
    """Use ffmpeg scdet/select filter to detect scene-change timestamps (seconds)."""
    ffmpeg = find_binary("ffmpeg")
    res = run_cmd(
        [
            ffmpeg,
            "-i",
            str(video_path),
            "-filter_complex",
            f"select='gt(scene,{threshold})',showinfo",
            "-f",
            "null",
            "-",
        ],
        check=False,
    )
    timestamps: list[float] = []
    for m in re.finditer(r"pts_time:([0-9]+(?:\.[0-9]+)?)", res.stderr):
        timestamps.append(round(float(m.group(1)), 3))
    return timestamps


def analyze_audio_dynamics(media_path: Path) -> dict[str, Any]:
    """Inspect audio loudness (volumedetect) and silence intervals (silencedetect)."""
    ffmpeg = find_binary("ffmpeg")
    vol_res = run_cmd(
        [ffmpeg, "-i", str(media_path), "-af", "volumedetect", "-vn", "-sn", "-dn", "-f", "null", "-"],
        check=False,
    )
    mean_vol = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", vol_res.stderr)
    max_vol = re.search(r"max_volume:\s*([-\d.]+)\s*dB", vol_res.stderr)

    sil_res = run_cmd(
        [
            ffmpeg,
            "-i",
            str(media_path),
            "-af",
            "silencedetect=noise=-35dB:d=0.35",
            "-vn",
            "-f",
            "null",
            "-",
        ],
        check=False,
    )
    silences: list[dict[str, float]] = []
    current_start: float | None = None
    for line in sil_res.stderr.splitlines():
        m_start = re.search(r"silence_start:\s*([-\d.]+)", line)
        m_end = re.search(r"silence_end:\s*([-\d.]+)\s*\|\s*silence_duration:\s*([-\d.]+)", line)
        if m_start:
            current_start = round(float(m_start.group(1)), 3)
        elif m_end:
            silences.append(
                {
                    "start": current_start if current_start is not None else 0.0,
                    "end": round(float(m_end.group(1)), 3),
                    "duration": round(float(m_end.group(2)), 3),
                }
            )
            current_start = None

    return {
        "mean_volume_db": float(mean_vol.group(1)) if mean_vol else None,
        "max_volume_db": float(max_vol.group(1)) if max_vol else None,
        "silences": silences,
    }


def extract_palette_from_frames(frames_dir: Path, top_k: int = 6) -> list[dict[str, Any]]:
    """Compute dominant colors across extracted frames if Pillow + numpy are available."""
    try:
        import numpy as np
        from PIL import Image
    except ImportError:
        return []

    frame_paths = sorted(frames_dir.glob("*.png"))[:12]
    if not frame_paths:
        return []

    pixels_list = []
    for fp in frame_paths:
        im = Image.open(fp).convert("RGB").resize((96, 96))
        pixels_list.append(np.asarray(im).reshape(-1, 3))
    all_px = np.vstack(pixels_list)
    # Quantize to buckets of 16 for crisp palette grouping
    quant = (all_px // 16) * 16 + 8
    colors, counts = np.unique(quant, axis=0, return_counts=True)
    order = np.argsort(-counts)
    total = int(all_px.shape[0])
    palette = []
    for idx in order[:top_k]:
        c = colors[idx].tolist()
        palette.append(
            {
                "hex": f"#{c[0]:02x}{c[1]:02x}{c[2]:02x}",
                "pct": round(int(counts[idx]) / total * 100, 2),
            }
        )
    return palette


def analyze_video(video_path: Path, out_dir: Path, fps: float = 2.0, scene_threshold: float = 0.3) -> dict[str, Any]:
    """Run full visual + audio analysis and write analysis.json + frames."""
    out_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    probe = summarize_probe(ffprobe_json(video_path))
    ffmpeg = find_binary("ffmpeg")

    run_cmd(
        [
            ffmpeg,
            "-y",
            "-i",
            str(video_path),
            "-vf",
            f"fps={fps},scale=720:-2",
            str(frames_dir / "f_%04d.png"),
        ]
    )

    scene_cuts = detect_scene_cuts(video_path, threshold=scene_threshold)
    audio_info = analyze_audio_dynamics(video_path) if probe.get("has_audio") else None
    palette = extract_palette_from_frames(frames_dir)

    frame_files = sorted(str(p) for p in frames_dir.glob("f_*.png"))
    report = {
        "source_video": str(video_path),
        "probe": probe,
        "scene_cuts_sec": scene_cuts,
        "audio_dynamics": audio_info,
        "dominant_palette": palette,
        "frames_dir": str(frames_dir),
        "frame_count": len(frame_files),
    }

    (out_dir / "analysis.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze a video's timing, scene cuts, colors, frames, and audio.")
    parser.add_argument("video", type=Path, help="Input video file")
    parser.add_argument("--out", "-o", type=Path, required=True, help="Output study directory")
    parser.add_argument("--fps", type=float, default=2.0, help="Frame extraction rate (default: 2.0 fps)")
    parser.add_argument("--scene-threshold", type=float, default=0.3, help="Scene cut sensitivity 0.1-0.6 (default: 0.3)")
    args = parser.parse_args()

    report = analyze_video(args.video, args.out, fps=args.fps, scene_threshold=args.scene_threshold)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
