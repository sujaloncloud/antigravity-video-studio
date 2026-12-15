# Antigravity Video Studio — Agent Playbook

This repository gives any Antigravity agent everything needed to **inspect Pinterest links**, **retrieve reference video + audio**, **extract OCR/bounding-box layouts & audio timestamps**, **synthesize voiceovers + procedural SFX**, and **produce studio-grade motion videos** (Remotion / FFmpeg) end-to-end from just a reference video.

## One-Time Setup on Any Machine
```bash
bash scripts/setup.sh          # Installs core Python deps (.venv) + verifies ffmpeg/ffprobe/node/npm
bash scripts/setup.sh --all    # Also installs OmniVoice/faster-whisper ML deps & Remotion node_modules
```

## End-to-End Video Production Playbook

### Step 1: Ingest & Inspect the Pinterest Link (or Local Video)
Never guess what is in a Pinterest link. Fetch it and extract the real media + frames:
```bash
python3 scripts/pin_fetch.py "<PINTEREST_URL>" --out projects/<slug>/reference --frames 12
```
Outputs in `projects/<slug>/reference/`:
- `pin_manifest.json` — title, description, creator, resolved URL, stream URLs, and `ffprobe` summary
- `video.mp4` — highest-resolution MP4 (or remuxed HLS `.m3u8` via `ffmpeg`)
- `audio.wav` & `audio.m4a` — extracted audio tracks (when audio exists)
- `thumbnail.*` — cover image
- `frames/frame_01.png ...` & `contact_sheet.jpg` — storyboard frames for visual inspection via `read_file`

### Step 2: Deep Visual, OCR Layout & Audio Timing Study
1. **Scene cuts, palette & audio dynamics**:
   ```bash
   python3 scripts/analyze_video.py projects/<slug>/reference/video.mp4 --out projects/<slug>/study --fps 2
   ```
2. **Exact OCR text + normalized `[x, y, w, h]` layout bounding boxes** (uses Apple Vision OCR on macOS + Pillow/numpy bounding boxes):
   ```bash
   python3 scripts/layout_study.py projects/<slug>/study/frames --out projects/<slug>/study/layout_study.json
   ```
3. **Reference audio transcript / active speech windows**:
   ```bash
   python3 scripts/transcribe_audio.py projects/<slug>/reference/audio.wav --out projects/<slug>/study/transcript.json
   ```
4. **Visually read `contact_sheet.jpg` and key frames** using `read_file` to record typography weight, border radii, margins, motion easing, and shot cadence.

### Step 3: Scaffold & Build the Video in Remotion
```bash
python3 scripts/new_project.py <slug> --pin "<PINTEREST_URL>"
```
Reusable motion primitives live in `projects/<slug>/remotion/src/components/MotionPrimitives.tsx`:
- `KineticMaskText` — overflow-masked spring text reveal
- `MotionCard` — spring-animated SaaS UI card
- `AnimatedCursor` — smooth spring pointer with click pulse

Render silent video:
```bash
cd projects/<slug>/remotion
npm install
npx remotion render src/index.ts MainVideo ../out/video_silent.mp4
```

### Step 4: Voiceover Generation, Procedural SFX, Audio Mastering & Muxing
1. **Generate voiceover lines** (uses `OmniVoice` voice cloning if installed, or macOS `say` fallback):
   ```bash
   python3 scripts/voice_gen.py --batch lines.json --out-dir projects/<slug>/audio/lines
   ```
2. **Generate procedural SFX** (`whoosh`, `pop`, `click`, `riser`, `sub_hit`):
   ```bash
   python3 scripts/sfx_gen.py all projects/<slug>/assets/sfx
   ```
3. **Assemble stems & master to `-14 LUFS`**:
   ```bash
   python3 scripts/audio_master.py assemble stems.json --duration <SEC> --out projects/<slug>/audio/voice_mastered.wav
   ```
4. **Mux voice + ducked music onto MP4**:
   ```bash
   python3 scripts/audio_master.py mux projects/<slug>/out/video_silent.mp4 \
     --voice projects/<slug>/audio/voice_mastered.wav \
     --music projects/<slug>/assets/bg.wav \
     --out projects/<slug>/out/final.mp4
   ```

### Step 5: Mandatory Post-Render Visual & Audio QA
```bash
python3 scripts/check_render.py projects/<slug>/out/final.mp4 --out projects/<slug>/qa
```
Always inspect `projects/<slug>/qa/contact_sheet.jpg` via `read_file` and confirm `qa_report.json` shows `"passed": true`.

## Rules for Agents
1. **Never fabricate visual inspection**: Always read `contact_sheet.jpg` / extracted PNGs via `read_file`.
2. **Keep tool paths portable**: Always resolve `ffmpeg`/`ffprobe` via `scripts/media_utils.py`.
3. **Match reference aspect ratio & pacing**: Lock width/height/fps and scene cut timing from `pin_manifest.json` + `study/analysis.json` unless the user specifies otherwise.
