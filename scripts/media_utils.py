"""Shared media and ffmpeg/ffprobe discovery utilities for Antigravity Video Studio."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Optional


COMMON_BIN_DIRS = [
    Path.home() / ".gemini" / "antigravity" / "bin",
    Path("/opt/homebrew/bin"),
    Path("/usr/local/bin"),
    Path("/usr/bin"),
]


def find_binary(name: str) -> str:
    """Locate a binary such as ffmpeg or ffprobe in PATH or common local locations."""
    found = shutil.which(name)
    if found:
        return found
    for directory in COMMON_BIN_DIRS:
        candidate = directory / name
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    raise FileNotFoundError(
        f"Could not find `{name}` in PATH or standard Antigravity/Homebrew bin paths. "
        f"Install ffmpeg or add it to PATH."
    )


def run_cmd(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    """Run a subprocess command and return CompletedProcess with captured text output."""
    return subprocess.run(
        cmd,
        text=True,
        capture_output=True,
        check=check,
    )


def ffprobe_json(media_path: str | Path) -> dict[str, Any]:
    """Run ffprobe on a media file and return parsed JSON stream/format metadata."""
    ffprobe = find_binary("ffprobe")
    res = run_cmd(
        [
            ffprobe,
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(media_path),
        ]
    )
    return json.loads(res.stdout or "{}")


def summarize_probe(probe: dict[str, Any]) -> dict[str, Any]:
    """Extract a clean human- and agent-friendly summary from ffprobe JSON."""
    fmt = probe.get("format", {})
    streams = probe.get("streams", [])
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    fps: Optional[float] = None
    if video_stream:
        raw_fps = video_stream.get("r_frame_rate") or video_stream.get("avg_frame_rate")
        if raw_fps and "/" in raw_fps:
            num, den = raw_fps.split("/", 1)
            try:
                den_f = float(den)
                if den_f > 0:
                    fps = round(float(num) / den_f, 3)
            except ValueError:
                fps = None

    duration = None
    if fmt.get("duration"):
        try:
            duration = round(float(fmt["duration"]), 3)
        except ValueError:
            duration = None

    return {
        "duration_sec": duration,
        "size_bytes": int(fmt["size"]) if str(fmt.get("size", "")).isdigit() else None,
        "bit_rate": int(fmt["bit_rate"]) if str(fmt.get("bit_rate", "")).isdigit() else None,
        "format_name": fmt.get("format_name"),
        "has_video": video_stream is not None,
        "has_audio": audio_stream is not None,
        "video": (
            {
                "codec": video_stream.get("codec_name"),
                "width": video_stream.get("width"),
                "height": video_stream.get("height"),
                "fps": fps,
                "pix_fmt": video_stream.get("pix_fmt"),
            }
            if video_stream
            else None
        ),
        "audio": (
            {
                "codec": audio_stream.get("codec_name"),
                "sample_rate": int(audio_stream["sample_rate"])
                if str(audio_stream.get("sample_rate", "")).isdigit()
                else None,
                "channels": audio_stream.get("channels"),
                "channel_layout": audio_stream.get("channel_layout"),
            }
            if audio_stream
            else None
        ),
    }
