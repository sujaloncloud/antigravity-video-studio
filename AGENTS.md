# Antigravity Video Studio — Agent Playbook

This repository gives any Antigravity agent everything needed to **inspect Pinterest links**, **retrieve reference video + audio**, **analyze pacing/palette/cuts**, and **produce studio-grade motion videos** (Remotion / FFmpeg) with mastered voiceover and ducked music.

## Core Capabilities & Workflow

When the user gives you a Pinterest link (`pinterest.com/pin/...` or `pin.it/...`) or asks to recreate/produce a video:

### Step 1: Ingest & Inspect the Pinterest Link
Never guess what is in a Pinterest link. Fetch it and extract the real media + frames:

```bash
python3 scripts/pin_fetch.py "<PINTEREST_URL>" --out projects/<slug>/reference --frames 12
```

What this produces in `projects/<slug>/reference/`:
- `pin_manifest.json` — title, description, creator, resolved URL, media type, best video/image URLs, and `ffprobe` summary (width, height, fps, duration, audio presence).
- `video.mp4` — highest-resolution progressive MP4 (or remuxed HLS `.m3u8` stream via `ffmpeg`).
- `audio.wav` & `audio.m4a` — extracted audio tracks (when the pin contains audio).
- `thumbnail.*` — high-res cover image.
- `frames/frame_01.png ...` & `contact_sheet.jpg` — evenly spaced storyboard frames so you can visually inspect every beat using `read_file`.

If you only want metadata & stream URLs without downloading media:
```bash
python3 scripts/pin_fetch.py "<PINTEREST_URL>" --inspect-only
```

### Step 2: Deep Visual & Audio Study
Before writing any animation code, analyze scene cuts, dominant colors, and audio timing:

```bash
python3 scripts/analyze_video.py projects/<slug>/reference/video.mp4 --out projects/<slug>/study --fps 2
```

Then **read `contact_sheet.jpg` and key `frames/*.png`** with `read_file` so you see exact typography, spacing, card radii, motion pacing, and color palette (`study/analysis.json`).

### Step 3: Scaffold & Build the Video
Create a clean project workspace with the Remotion starter template:

```bash
python3 scripts/new_project.py <slug> --pin "<PINTEREST_URL>"
```

Install & render inside `projects/<slug>/remotion/`:
```bash
cd projects/<slug>/remotion
npm install
npx remotion render src/index.ts MainVideo ../out/video_silent.mp4
```

### Step 4: Voiceover Assembly, Audio Mastering & Muxing
- Master a voice track to broadcast loudness (`-14 LUFS`, 80 Hz high-pass, presence EQ, compression):
  ```bash
  python3 scripts/audio_master.py master-voice raw_voice.wav audio/voice_mastered.wav
  ```
- Assemble timed voiceover stems from a JSON timeline (`[{"start": 0.2, "path": "line1.wav"}, ...]`):
  ```bash
  python3 scripts/audio_master.py assemble stems.json --duration 30.0 --out audio/voice_mastered.wav
  ```
- Mix mastered voice + ducked background music onto the rendered video:
  ```bash
  python3 scripts/audio_master.py mux out/video_silent.mp4 --voice audio/voice_mastered.wav --music assets/bg.wav --out out/final.mp4
  ```

### Step 5: Mandatory Post-Render QA
Always verify the final MP4 before delivering it to the user:

```bash
python3 scripts/check_render.py projects/<slug>/out/final.mp4 --out projects/<slug>/qa
```

Inspect `projects/<slug>/qa/contact_sheet.jpg` and `qa_report.json` to confirm:
- Non-blank frames, clean typography, zero overlapping/clipped text
- Correct aspect ratio, fps, duration
- Active audio stream with healthy levels (`passed: true`)

## Rules for Agents
1. **Never fabricate visual inspection**: Always view `contact_sheet.jpg` / extracted PNGs via `read_file` after downloading or rendering.
2. **Keep tool paths portable**: Use `scripts/media_utils.py` (`find_binary("ffmpeg")`) instead of hardcoded machine paths.
3. **Preserve aspect ratio & pacing**: Match the reference pin's aspect ratio (commonly `1080x1920` 9:16 or `1080x1080` 1:1) and scene-cut cadence unless the user specifies otherwise.
