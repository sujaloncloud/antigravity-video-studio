#!/usr/bin/env python3
"""Extract frame-by-frame layout bounding boxes, dominant colors, and OCR text (on macOS).

Usage:
  python3 scripts/layout_study.py projects/my_pin/frames --out projects/my_pin/layout_study.json
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image


SCRIPT_DIR = Path(__file__).resolve().parent


def analyze_frame_layout(frame_path: Path, bg_threshold: int = 18) -> dict[str, Any]:
    """Find content bounding box relative to corner background color and top colors."""
    im = Image.open(frame_path).convert("RGB")
    w, h = im.size
    arr = np.asarray(im, dtype=np.int16)
    bg_color = arr[0, 0]

    diff = np.max(np.abs(arr - bg_color), axis=2)
    rows = np.where(np.any(diff > bg_threshold, axis=1))[0]
    cols = np.where(np.any(diff > bg_threshold, axis=0))[0]

    bbox = None
    if len(rows) > 0 and len(cols) > 0:
        bbox = {
            "x": round(int(cols[0]) / w, 3),
            "y": round(int(rows[0]) / h, 3),
            "w": round(int(cols[-1] - cols[0]) / w, 3),
            "h": round(int(rows[-1] - rows[0]) / h, 3),
        }

    small = np.asarray(im.resize((72, 72))).reshape(-1, 3)
    quant = (small // 16) * 16 + 8
    colors, counts = np.unique(quant, axis=0, return_counts=True)
    order = np.argsort(-counts)
    total = int(small.shape[0])
    top_colors = [
        {
            "hex": f"#{colors[i][0]:02x}{colors[i][1]:02x}{colors[i][2]:02x}",
            "pct": round(int(counts[i]) / total * 100, 2),
        }
        for i in order[:5]
        if (counts[i] / total) > 0.01
    ]

    return {
        "frame": frame_path.name,
        "width": w,
        "height": h,
        "bg_hex": f"#{int(bg_color[0]):02x}{int(bg_color[1]):02x}{int(bg_color[2]):02x}",
        "content_bbox": bbox,
        "top_colors": top_colors,
    }


def run_apple_vision_ocr(frames_dir: Path) -> dict[str, list[dict[str, Any]]]:
    """Run Apple Vision OCR via swift if available on macOS; returns frame -> texts map."""
    swift_bin = shutil.which("swift")
    ocr_script = SCRIPT_DIR / "ocr_frames.swift"
    if not swift_bin or not ocr_script.exists():
        return {}

    res = subprocess.run(
        [swift_bin, str(ocr_script), str(frames_dir)],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0 or not res.stdout.strip():
        return {}
    try:
        items = json.loads(res.stdout)
        return {item["frame"]: item.get("texts", []) for item in items if isinstance(item, dict)}
    except json.JSONDecodeError:
        return {}


def study_frames(frames_dir: Path, out_json: Path | None = None) -> dict[str, Any]:
    """Analyze layout bounding boxes, colors, and OCR across all frames in frames_dir."""
    frame_files = sorted(
        p for p in frames_dir.iterdir() if p.suffix.lower() in {".png", ".jpg", ".jpeg"}
    )
    ocr_map = run_apple_vision_ocr(frames_dir)

    frames_report = []
    for fp in frame_files:
        entry = analyze_frame_layout(fp)
        if fp.name in ocr_map:
            entry["ocr_texts"] = ocr_map[fp.name]
        frames_report.append(entry)

    report = {
        "frames_dir": str(frames_dir),
        "frame_count": len(frames_report),
        "ocr_enabled": bool(ocr_map),
        "frames": frames_report,
    }
    if out_json:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze frame layout bounding boxes, colors, and OCR text.")
    parser.add_argument("frames_dir", type=Path)
    parser.add_argument("--out", "-o", type=Path, default=None)
    args = parser.parse_args()

    report = study_frames(args.frames_dir, out_json=args.out)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
