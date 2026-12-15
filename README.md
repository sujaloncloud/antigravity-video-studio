# Antigravity Video Studio

A self-contained toolkit and agent playbook for **inspecting Pinterest links**, **retrieving video & audio**, **studying frames & pacing**, and **producing Remotion / FFmpeg videos** so any fresh Antigravity session can reproduce the full video workflow using just this repository.

## What's Inside

| Path | Purpose |
| --- | --- |
| `AGENTS.md` / `GEMINI.md` | Agent instructions & full production playbook |
| `.agents/skills/` | Auto-discovered skills (`pinterest-video-ingest`, `video-production-pipeline`) |
| `scripts/pin_fetch.py` | Resolve `pinterest.com` / `pin.it` URLs, download MP4 or HLS video, extract `.wav` + `.m4a` audio, thumbnail, and storyboard contact sheet |
| `scripts/analyze_video.py` | Extract frames, detect scene cuts, compute dominant hex palette, and analyze audio loudness/silences |
| `scripts/audio_master.py` | Assemble timed voiceover stems, master voice (`-14 LUFS`, EQ, compression), duck background music, and mux onto MP4 |
| `scripts/check_render.py` | Post-render QA: stream probe, audio level checks, contact sheet extraction |
| `scripts/new_project.py` | Scaffold a new project under `projects/<slug>/` with the Remotion starter |
| `templates/remotion-starter/` | Ready-to-render Remotion 4 TypeScript starter (`1080x1920`, 30 fps) |

## Prerequisites

- **Python 3.10+** (core `pin_fetch.py` uses Python stdlib; `Pillow` + `numpy` enable dominant-color palette extraction)
- **FFmpeg & FFprobe** in `PATH` or `~/.gemini/antigravity/bin`
- **Node.js 18+ / npm** (for Remotion rendering in `templates/remotion-starter/`)

```bash
pip install -r requirements.txt
```

## Quick Start

### 1. Inspect a Pinterest link & retrieve video + audio
```bash
python3 scripts/pin_fetch.py "https://www.pinterest.com/pin/1092826665860982336/" --out projects/sample_pin
```
Outputs:
- `projects/sample_pin/video.mp4`
- `projects/sample_pin/audio.wav` & `audio.m4a` (when audio exists)
- `projects/sample_pin/thumbnail.*`
- `projects/sample_pin/contact_sheet.jpg` & `frames/frame_01.png...`
- `projects/sample_pin/pin_manifest.json`

### 2. Study scene cuts, palette, and audio dynamics
```bash
python3 scripts/analyze_video.py projects/sample_pin/video.mp4 --out projects/sample_pin/study
```

### 3. Start a new video project & render
```bash
python3 scripts/new_project.py my-reel --pin "https://www.pinterest.com/pin/1092826665860982336/"
cd projects/my-reel/remotion
npm install
npx remotion render src/index.ts MainVideo ../out/video_silent.mp4
```

### 4. Master voiceover + ducked music & run QA
```bash
python3 scripts/audio_master.py mux projects/my-reel/out/video_silent.mp4 \
  --voice projects/my-reel/audio/voice.wav \
  --music projects/my-reel/assets/music.wav \
  --out projects/my-reel/out/final.mp4

python3 scripts/check_render.py projects/my-reel/out/final.mp4 --out projects/my-reel/qa
```

## Run Tests
```bash
python3 -m unittest discover -s tests -v
```
