#!/usr/bin/env python3
"""Master voiceover tracks, assemble timed audio stems, duck background music, and mux onto video.

Usage examples:
  # Master a single voice track to broadcast loudness (-14 LUFS) with crisp EQ & compression:
  python3 scripts/audio_master.py master-voice voice_raw.wav voice_mastered.wav

  # Assemble timed stems from a JSON timeline [{"start": 0.2, "path": "line1.wav"}, ...]:
  python3 scripts/audio_master.py assemble stems.json --duration 30.0 --out assembled.wav --master

  # Mix mastered voice + background music (auto-ducked) and mux onto video:
  python3 scripts/audio_master.py mux video_silent.mp4 --voice voice_mastered.wav --music bg.wav --out final.mp4
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from media_utils import ffprobe_json, find_binary, run_cmd, summarize_probe


VOICE_MASTER_FILTER = (
    "highpass=f=80,"
    "equalizer=f=3200:t=q:w=1.5:g=3.0,"
    "treble=g=3.0:f=8000,"
    "compand=attacks=0.02:decays=0.1:points=-60/-60|-24/-18|-12/-8|0/-3:soft-knee=6,"
    "loudnorm=I=-14:TP=-1.0:LRA=7"
)


def master_voice(input_audio: Path, output_audio: Path, sample_rate: int = 44100) -> Path:
    """Apply high-pass, presence EQ, compression, and -14 LUFS loudnorm to voiceover."""
    ffmpeg = find_binary("ffmpeg")
    output_audio.parent.mkdir(parents=True, exist_ok=True)
    run_cmd(
        [
            ffmpeg,
            "-y",
            "-i",
            str(input_audio),
            "-af",
            VOICE_MASTER_FILTER,
            "-ar",
            str(sample_rate),
            str(output_audio),
        ]
    )
    return output_audio


def assemble_stems(
    stems_json: Path,
    total_duration: float,
    output_wav: Path,
    sample_rate: int = 44100,
    apply_master: bool = True,
) -> Path:
    """Place timed audio stems onto a single timeline using ffmpeg adelay + amix."""
    stems = json.loads(stems_json.read_text(encoding="utf-8"))
    if not isinstance(stems, list) or not stems:
        raise ValueError("stems JSON must be a non-empty list of {'start': float, 'path': str}")

    ffmpeg = find_binary("ffmpeg")
    output_wav.parent.mkdir(parents=True, exist_ok=True)

    inputs: list[str] = []
    filters: list[str] = []
    labels: list[str] = []

    for idx, item in enumerate(stems):
        start_sec = float(item["start"])
        stem_path = Path(item["path"])
        if not stem_path.is_absolute():
            stem_path = (stems_json.parent / stem_path).resolve()
        inputs.extend(["-i", str(stem_path)])
        delay_ms = max(0, int(round(start_sec * 1000)))
        gain = float(item.get("gain", 1.0))
        lbl = f"s{idx}"
        filters.append(
            f"[{idx}:a]aresample={sample_rate},aformat=channel_layouts=mono,volume={gain},"
            f"adelay={delay_ms}|{delay_ms}[{lbl}]"
        )
        labels.append(f"[{lbl}]")

    mix_chain = f"{''.join(labels)}amix=inputs={len(stems)}:duration=longest:normalize=0,apad,atrim=0:{total_duration:.3f}"
    if apply_master:
        mix_chain += f",{VOICE_MASTER_FILTER}"
    mix_chain += "[outa]"
    filters.append(mix_chain)

    run_cmd(
        [
            ffmpeg,
            "-y",
            *inputs,
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[outa]",
            "-ar",
            str(sample_rate),
            str(output_wav),
        ]
    )
    return output_wav


def mux_video_audio(
    video_in: Path,
    output_mp4: Path,
    voice: Path | None = None,
    music: Path | None = None,
    music_volume: float = 0.24,
    fade_out_sec: float = 1.2,
) -> Path:
    """Mux voice and/or ducked background music onto a video file."""
    if not voice and not music:
        raise ValueError("Provide at least one of --voice or --music.")

    ffmpeg = find_binary("ffmpeg")
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    probe = summarize_probe(ffprobe_json(video_in))
    dur = probe.get("duration_sec") or 30.0
    fade_start = max(0.0, dur - fade_out_sec)

    if voice and music:
        filter_complex = (
            f"[1:a]volume=1.0[v];"
            f"[2:a]volume={music_volume},atrim=0:{dur:.3f},afade=t=out:st={fade_start:.3f}:d={fade_out_sec:.3f}[m];"
            f"[v][m]amix=inputs=2:duration=first:dropout_transition=2,loudnorm=I=-14:TP=-1.0:LRA=7[outa]"
        )
        run_cmd(
            [
                ffmpeg,
                "-y",
                "-i",
                str(video_in),
                "-i",
                str(voice),
                "-i",
                str(music),
                "-filter_complex",
                filter_complex,
                "-map",
                "0:v",
                "-map",
                "[outa]",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "256k",
                "-shortest",
                str(output_mp4),
            ]
        )
    else:
        audio_src = voice or music
        assert audio_src is not None
        run_cmd(
            [
                ffmpeg,
                "-y",
                "-i",
                str(video_in),
                "-i",
                str(audio_src),
                "-map",
                "0:v",
                "-map",
                "1:a",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "256k",
                "-shortest",
                str(output_mp4),
            ]
        )
    return output_mp4


def main() -> int:
    parser = argparse.ArgumentParser(description="Voice mastering, stem timeline assembly, and audio/video muxing.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_master = sub.add_parser("master-voice", help="Master a raw voiceover WAV/MP3/AAC to crisp -14 LUFS WAV")
    p_master.add_argument("input", type=Path)
    p_master.add_argument("output", type=Path)

    p_asm = sub.add_parser("assemble", help="Assemble timed voice stems JSON onto a single timeline")
    p_asm.add_argument("stems_json", type=Path)
    p_asm.add_argument("--duration", type=float, required=True)
    p_asm.add_argument("--out", type=Path, required=True)
    p_asm.add_argument("--no-master", action="store_true")

    p_mux = sub.add_parser("mux", help="Mux voice and/or ducked background music onto a video")
    p_mux.add_argument("video", type=Path)
    p_mux.add_argument("--voice", type=Path, default=None)
    p_mux.add_argument("--music", type=Path, default=None)
    p_mux.add_argument("--music-volume", type=float, default=0.24)
    p_mux.add_argument("--out", type=Path, required=True)

    args = parser.parse_args()
    if args.cmd == "master-voice":
        out = master_voice(args.input, args.output)
    elif args.cmd == "assemble":
        out = assemble_stems(args.stems_json, args.duration, args.out, apply_master=not args.no_master)
    else:
        out = mux_video_audio(args.video, args.out, voice=args.voice, music=args.music, music_volume=args.music_volume)

    print(json.dumps({"output": str(out)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
