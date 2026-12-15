#!/usr/bin/env python3
"""Scaffold a new video project workspace under projects/<slug>/ from the Remotion starter template.

Usage:
  python3 scripts/new_project.py my-product-launch --pin "https://www.pinterest.com/pin/..."
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from pin_fetch import fetch_pin


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", text.strip().lower()).strip("-")
    return slug or "video-project"


def create_project(name: str, pin_url: str | None = None, frames: int = 12) -> Path:
    slug = slugify(name)
    proj_dir = REPO_ROOT / "projects" / slug
    proj_dir.mkdir(parents=True, exist_ok=True)
    (proj_dir / "assets").mkdir(exist_ok=True)
    (proj_dir / "audio").mkdir(exist_ok=True)
    (proj_dir / "out").mkdir(exist_ok=True)

    template_dir = REPO_ROOT / "templates" / "remotion-starter"
    remotion_dest = proj_dir / "remotion"
    if template_dir.exists() and not remotion_dest.exists():
        shutil.copytree(template_dir, remotion_dest)

    if pin_url:
        fetch_pin(pin_url, out_dir=proj_dir / "reference", num_frames=frames)

    return proj_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a new video project folder with optional Pinterest reference ingest.")
    parser.add_argument("name", help="Project name / slug")
    parser.add_argument("--pin", default=None, help="Optional Pinterest reference URL to ingest into reference/")
    parser.add_argument("--frames", type=int, default=12, help="Number of reference frames to extract")
    args = parser.parse_args()

    proj = create_project(args.name, pin_url=args.pin, frames=args.frames)
    print(f"Project created at: {proj}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
