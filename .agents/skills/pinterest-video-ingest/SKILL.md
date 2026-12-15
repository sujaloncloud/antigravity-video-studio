---
name: pinterest-video-ingest
description: Inspect any Pinterest link (pinterest.com/pin/... or pin.it/...), retrieve the highest-quality video and audio streams, and extract storyboard frames and contact sheets for visual inspection.
---

# Pinterest Video Ingest

Use this skill whenever the user shares a Pinterest URL or asks you to look at, download, or extract video/audio from a Pinterest pin.

## Workflow

1. Run `pin_fetch.py` from the repository root:
   ```bash
   python3 scripts/pin_fetch.py "<PINTEREST_URL>" --out projects/<slug>/reference --frames 12
   ```
   - Use `--inspect-only` first if you only need metadata and stream URLs without downloading.
2. Read `projects/<slug>/reference/pin_manifest.json` to check:
   - `title`, `description`, `creator`, `media_type`
   - `probe` (resolution, fps, duration, `has_audio`)
   - `files` (`video`, `wav`, `m4a`, `thumbnail`, `manifest`)
3. Visually inspect the downloaded pin by reading `projects/<slug>/reference/contact_sheet.jpg` (and individual `frames/frame_XX.png` files as needed) via `read_file`.
4. If the pin has audio (`files.wav`), run `analyze_video.py` to get scene cut timestamps, dominant hex palette, and audio volume/silence intervals:
   ```bash
   python3 scripts/analyze_video.py projects/<slug>/reference/video.mp4 --out projects/<slug>/study --fps 2
   ```
5. Summarize what you actually observed in the manifest, frames, and audio analysis.
