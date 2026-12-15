---
name: video-production-pipeline
description: Produce, recreate, or edit motion-graphics videos end-to-end using reference studies, Remotion templates, voiceover/music audio mastering, and post-render visual/audio QA.
---

# Video Production Pipeline

Use this skill when building a new video, recreating a reference pin's motion style, or mastering/muxing audio onto rendered video.

## End-to-End Steps

1. **Scaffold Project**:
   ```bash
   python3 scripts/new_project.py <slug> [--pin "<PINTEREST_URL>"]
   ```
2. **Analyze Reference (if provided)**:
   - Inspect `projects/<slug>/reference/contact_sheet.jpg` and key frames with `read_file`.
   - Run `python3 scripts/analyze_video.py projects/<slug>/reference/video.mp4 --out projects/<slug>/study` to capture `scene_cuts_sec`, `dominant_palette`, and `audio_dynamics`.
3. **Author Video in Remotion (`projects/<slug>/remotion/`)**:
   - Match target resolution (`1080x1920` vertical reel, `1080x1080` square, or `1920x1080` landscape) and FPS in `src/Root.tsx`.
   - Install dependencies (`npm install`) and render silent or scored video:
     ```bash
     npx remotion render src/index.ts MainVideo ../out/video_silent.mp4
     ```
4. **Audio Assembly & Mastering**:
   - Assemble timed voiceover stems if multiple lines exist:
     ```bash
     python3 scripts/audio_master.py assemble stems.json --duration <SEC> --out ../audio/voice_mastered.wav
     ```
   - Or master a single raw voiceover file:
     ```bash
     python3 scripts/audio_master.py master-voice raw.wav ../audio/voice_mastered.wav
     ```
   - Mux voice and ducked music onto the rendered video:
     ```bash
     python3 scripts/audio_master.py mux ../out/video_silent.mp4 --voice ../audio/voice_mastered.wav --music ../assets/bg.wav --out ../out/final.mp4
     ```
5. **Post-Render QA (Required)**:
   ```bash
   python3 scripts/check_render.py projects/<slug>/out/final.mp4 --out projects/<slug>/qa
   ```
   - Open `projects/<slug>/qa/contact_sheet.jpg` with `read_file` to verify layout, contrast, and text legibility before reporting completion.
