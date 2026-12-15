# GEMINI.md — Antigravity Video Studio Context

Read [AGENTS.md](./AGENTS.md) for the complete video production playbook.

Quick commands:
- Inspect & download Pinterest pin (video + audio + frames): `python3 scripts/pin_fetch.py "<URL>" --out projects/<slug>/reference`
- Deep scene/color/audio analysis: `python3 scripts/analyze_video.py <video.mp4> --out projects/<slug>/study`
- Scaffold new Remotion project: `python3 scripts/new_project.py <slug> --pin "<URL>"`
- Master & mux audio: `python3 scripts/audio_master.py mux <video.mp4> --voice <voice.wav> --music <bg.wav> --out <final.mp4>`
- Verify final render: `python3 scripts/check_render.py <final.mp4> --out projects/<slug>/qa`
