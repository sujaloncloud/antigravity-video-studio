#!/usr/bin/env python3
"""Generate voiceover WAV lines via OmniVoice (if installed) or macOS `say` fallback.

Usage:
  # Single line:
  python3 scripts/voice_gen.py "Build bigger carts." --out audio/line1.wav

  # With OmniVoice reference voice cloning:
  python3 scripts/voice_gen.py "Build bigger carts." --out audio/line1.wav \
    --ref-audio ref.wav --ref-text "Original reference transcript." --speed 1.1

  # Batch JSON [{"id": "s01", "text": "...", "speed": 1.05}, ...]:
  python3 scripts/voice_gen.py --batch lines.json --out-dir audio/lines/
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from media_utils import find_binary, run_cmd


def _generate_with_omnivoice(
    items: list[dict[str, Any]],
    out_dir: Path,
    ref_audio: str | None,
    ref_text: str | None,
    instruct: str | None,
    model_id: str,
) -> list[dict[str, Any]]:
    import soundfile as sf
    import torch
    from omnivoice import OmniVoice

    device = "mps" if torch.backends.mps.is_available() else ("cuda" if torch.cuda.is_available() else "cpu")
    model = OmniVoice.from_pretrained(model_id, device_map=device)
    outputs = []
    for item in items:
        dest = out_dir / f"{item['id']}.wav"
        kwargs: dict[str, Any] = {
            "text": item["text"],
            "speed": float(item.get("speed", 1.0)),
        }
        if ref_audio:
            kwargs["ref_audio"] = ref_audio
        if ref_text:
            kwargs["ref_text"] = ref_text
        if instruct:
            kwargs["instruct"] = instruct
        wavs = model.generate(**kwargs)
        sf.write(str(dest), wavs[0], 24000)
        outputs.append({"id": item["id"], "path": str(dest), "engine": "omnivoice"})
    return outputs


def _generate_with_macos_say(items: list[dict[str, Any]], out_dir: Path, voice: str | None) -> list[dict[str, Any]]:
    say_bin = shutil.which("say")
    if not say_bin:
        raise RuntimeError(
            "Neither `omnivoice` nor macOS `say` is available. Install `requirements-ml.txt` for OmniVoice."
        )
    ffmpeg = find_binary("ffmpeg")
    outputs = []
    for item in items:
        aiff_path = out_dir / f"{item['id']}.aiff"
        wav_path = out_dir / f"{item['id']}.wav"
        cmd = [say_bin, "-o", str(aiff_path)]
        if voice:
            cmd.extend(["-v", voice])
        wpm = int(round(175 * float(item.get("speed", 1.0))))
        cmd.extend(["-r", str(wpm), item["text"]])
        subprocess.run(cmd, check=True)
        run_cmd([ffmpeg, "-y", "-i", str(aiff_path), "-ar", "24000", "-ac", "1", str(wav_path)])
        aiff_path.unlink(missing_ok=True)
        outputs.append({"id": item["id"], "path": str(wav_path), "engine": "macos_say"})
    return outputs


def generate_voice_lines(
    items: list[dict[str, Any]],
    out_dir: Path,
    ref_audio: str | None = None,
    ref_text: str | None = None,
    instruct: str | None = None,
    model_id: str = "k2-fsa/OmniVoice",
    say_voice: str | None = None,
) -> list[dict[str, Any]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        return _generate_with_omnivoice(items, out_dir, ref_audio, ref_text, instruct, model_id)
    except ImportError:
        return _generate_with_macos_say(items, out_dir, say_voice)


def main() -> int:
    parser = argparse.ArgumentParser(description="Synthesize voiceover lines (OmniVoice or macOS `say` fallback).")
    parser.add_argument("text", nargs="?", default=None, help="Single text line to synthesize")
    parser.add_argument("--out", type=Path, default=None, help="Output WAV path for single line")
    parser.add_argument("--batch", type=Path, default=None, help="JSON list of {id, text, speed}")
    parser.add_argument("--out-dir", type=Path, default=Path("audio/lines"))
    parser.add_argument("--ref-audio", default=None, help="Reference WAV for OmniVoice cloning")
    parser.add_argument("--ref-text", default=None, help="Transcript of reference WAV")
    parser.add_argument("--instruct", default=None, help="Voice style prompt for OmniVoice")
    parser.add_argument("--model-id", default="k2-fsa/OmniVoice")
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--voice", default=None, help="macOS `say` voice name if fallback is used")
    args = parser.parse_args()

    if args.batch:
        items = json.loads(args.batch.read_text(encoding="utf-8"))
        out_dir = args.out_dir
    elif args.text:
        if args.out:
            out_dir = args.out.parent
            stem = args.out.stem
        else:
            out_dir = args.out_dir
            stem = "line_01"
        items = [{"id": stem, "text": args.text, "speed": args.speed}]
    else:
        parser.error("Provide either positional `text` or `--batch <file.json>`.")
        return 2

    res = generate_voice_lines(
        items,
        out_dir,
        ref_audio=args.ref_audio,
        ref_text=args.ref_text,
        instruct=args.instruct,
        model_id=args.model_id,
        say_voice=args.voice,
    )
    print(json.dumps({"lines": res}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
