# Antigravity Video Studio

A self-contained toolkit, dependency setup, and agent playbook for **inspecting Pinterest links**, **retrieving video & audio**, **extracting OCR/layout bounding boxes & transcripts**, **generating voiceovers & procedural SFX**, and **producing Remotion / FFmpeg videos** end-to-end.

## Setup

```bash
# Core setup (.venv + Pillow, numpy, soundfile, scipy + ffmpeg/node check)
bash scripts/setup.sh

# Full setup (also installs OmniVoice, torch, faster-whisper, and Remotion node_modules)
bash scripts/setup.sh --all
```

## Included Tools

| Path | Purpose |
| --- | --- |
| `AGENTS.md` / `GEMINI.md` | Complete agent instructions & shot-by-shot playbook |
| `.agents/skills/` | Auto-discovered Antigravity skills (`pinterest-video-ingest`, `video-production-pipeline`) |
| `scripts/setup.sh` | Checks `ffmpeg`/`ffprobe`/`node`/`npm`/`swift`, creates `.venv`, installs dependencies, runs tests |
| `scripts/pin_fetch.py` | Resolve `pinterest.com` / `pin.it` URLs, download MP4/HLS video, extract `.wav` + `.m4a` audio, thumbnail, and storyboard |
| `scripts/analyze_video.py` | Extract frames, detect scene cuts, dominant hex palette, and audio loudness/silences |
| `scripts/layout_study.py` + `ocr_frames.swift` | Extract content bounding boxes, per-frame colors, and macOS Apple Vision OCR text + coordinates |
| `scripts/transcribe_audio.py` | Transcribe reference audio with word timestamps (`faster-whisper`) or extract active speech windows (`ffmpeg`) |
| `scripts/voice_gen.py` | Generate voiceover lines via `OmniVoice` voice cloning (or macOS `say` fallback) |
| `scripts/sfx_gen.py` | Synthesize procedural `whoosh`, `pop`, `click`, `riser`, and `sub_hit` WAVs |
| `scripts/audio_master.py` | Assemble timed stems, master voice (`-14 LUFS`), duck background music, and mux onto MP4 |
| `scripts/check_render.py` | Post-render QA: stream probe, audio level checks, QA contact sheet |
| `scripts/new_project.py` | Scaffold a project under `projects/<slug>/` with Remotion starter + motion primitives |
| `templates/remotion-starter/` | Remotion 4 TypeScript starter (`1080x1920`, 30 fps) + `MotionPrimitives.tsx` |

## Run Tests

```bash
.venv/bin/python -m unittest discover -s tests -v
```
