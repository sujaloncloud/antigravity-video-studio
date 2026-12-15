#!/usr/bin/env python3
"""Inspect a Pinterest pin URL and retrieve its video, audio, thumbnail, metadata, and storyboard frames.

Usage:
  python3 scripts/pin_fetch.py "https://www.pinterest.com/pin/1092826665860982336/"
  python3 scripts/pin_fetch.py "https://pin.it/7BSvA4am1" --out refs/my_pin --frames 16
  python3 scripts/pin_fetch.py "<url>" --inspect-only
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Optional

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from media_utils import ffprobe_json, find_binary, run_cmd, summarize_probe


USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)


def extract_pin_id(url: str) -> Optional[str]:
    """Extract numeric Pinterest pin ID from a resolved pin URL if present."""
    match = re.search(r"/pin/(?:[^/?#]*--)?(\d+)", url)
    return match.group(1) if match else None


def resolve_and_fetch_html(url: str, timeout: int = 20) -> tuple[str, str]:
    """Follow redirects (including pin.it shortlinks) and return (final_url, html_text)."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        final_url = resp.geturl()
        raw = resp.read()
    return final_url, raw.decode("utf-8", errors="ignore")


def _walk_json(obj: Any):
    """Yield every dict/list node inside arbitrary nested JSON."""
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from _walk_json(v)
    elif isinstance(obj, list):
        for item in obj:
            yield from _walk_json(item)


def parse_meta_tags(page_html: str) -> dict[str, str]:
    """Extract og:* and twitter:* meta tag contents from HTML."""
    tags: dict[str, str] = {}
    for pattern in (
        r'<meta[^>]+(?:property|name)=["\']([^"\']+)["\'][^>]+content=["\']([^"\']*)["\']',
        r'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']([^"\']+)["\']',
    ):
        for m in re.finditer(pattern, page_html, re.IGNORECASE):
            if pattern.startswith("<meta[^>]+(?:property"):
                k, v = m.group(1), m.group(2)
            else:
                v, k = m.group(1), m.group(2)
            tags.setdefault(k.strip(), html_lib.unescape(v.strip()))
    return tags


def extract_pws_json_blobs(page_html: str) -> list[dict[str, Any]]:
    """Extract JSON blobs from __PWS_DATA__, __PWS_INITIAL_PROPS__, or ld+json scripts."""
    blobs: list[dict[str, Any]] = []
    patterns = [
        r'<script[^>]*id=["\']__PWS_DATA__["\'][^>]*>(.*?)</script>',
        r'<script[^>]*id=["\']__PWS_INITIAL_PROPS__["\'][^>]*>(.*?)</script>',
        r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    ]
    for pat in patterns:
        for match in re.finditer(pat, page_html, re.DOTALL | re.IGNORECASE):
            raw = match.group(1).strip()
            if not raw:
                continue
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    blobs.append(parsed)
                elif isinstance(parsed, list):
                    for item in parsed:
                        if isinstance(item, dict):
                            blobs.append(item)
            except json.JSONDecodeError:
                continue
    return blobs


def _pick_best_video_candidates(video_list: dict[str, Any]) -> list[dict[str, Any]]:
    """Rank video stream entries from Pinterest video_list JSON."""
    candidates: list[dict[str, Any]] = []
    for key, val in video_list.items():
        if not isinstance(val, dict):
            continue
        stream_url = val.get("url")
        if not isinstance(stream_url, str) or not stream_url.startswith("http"):
            continue
        is_mp4 = ".mp4" in stream_url.lower()
        is_hls = ".m3u8" in stream_url.lower()
        width = int(val.get("width") or 0)
        height = int(val.get("height") or 0)
        duration_ms = val.get("duration")
        # Prefer progressive MP4 over HLS, then higher pixel area.
        score = (1_000_000_000 if is_mp4 else (100_000_000 if is_hls else 0)) + (width * height)
        candidates.append(
            {
                "key": key,
                "url": stream_url,
                "kind": "mp4" if is_mp4 else ("hls" if is_hls else "other"),
                "width": width or None,
                "height": height or None,
                "duration_ms": duration_ms,
                "score": score,
            }
        )
    candidates.sort(key=lambda c: c["score"], reverse=True)
    return candidates


def parse_pinterest_html(page_html: str, final_url: str) -> dict[str, Any]:
    """Parse Pinterest HTML to extract title, description, video streams, and image URLs."""
    meta = parse_meta_tags(page_html)
    blobs = extract_pws_json_blobs(page_html)
    pin_id = extract_pin_id(final_url)

    title = meta.get("og:title") or meta.get("twitter:title")
    description = meta.get("og:description") or meta.get("description")
    creator = None
    video_candidates: list[dict[str, Any]] = []
    image_urls: list[str] = []

    if meta.get("og:image"):
        image_urls.append(meta["og:image"])

    for blob in blobs:
        for node in _walk_json(blob):
            if not isinstance(node, dict):
                continue
            # Match structured pin data
            if "videos" in node and isinstance(node["videos"], dict):
                vlist = node["videos"].get("video_list")
                if isinstance(vlist, dict):
                    video_candidates.extend(_pick_best_video_candidates(vlist))
            if "story_pin_data" in node and isinstance(node["story_pin_data"], dict):
                for page in node["story_pin_data"].get("pages", []) or []:
                    for block in page.get("blocks", []) or []:
                        v = block.get("video")
                        if isinstance(v, dict) and isinstance(v.get("video_list"), dict):
                            video_candidates.extend(_pick_best_video_candidates(v["video_list"]))
            if not title and isinstance(node.get("title"), str) and node["title"].strip():
                title = node["title"].strip()
            if not description and isinstance(node.get("description"), str) and node["description"].strip():
                description = node["description"].strip()
            if not creator and isinstance(node.get("pinner"), dict):
                creator = node["pinner"].get("username") or node["pinner"].get("full_name")
            if isinstance(node.get("images"), dict):
                orig = node["images"].get("orig")
                if isinstance(orig, dict) and isinstance(orig.get("url"), str):
                    image_urls.append(orig["url"])

    # Regex fallbacks directly from raw HTML (handles escaped or unescaped URLs)
    unescaped_html = page_html.replace("\\u002F", "/").replace("\\/", "/")
    raw_mp4s = re.findall(r'https://[^\s"\'<>\\]+?\.mp4(?:\?[^\s"\'<>\\]*)?', unescaped_html)
    raw_m3u8s = re.findall(r'https://[^\s"\'<>\\]+?\.m3u8(?:\?[^\s"\'<>\\]*)?', unescaped_html)
    raw_imgs = re.findall(r'https://i\.pinimg\.com/[^\s"\'<>\\]+?\.(?:jpg|jpeg|png|webp)', unescaped_html)

    seen_urls = {c["url"] for c in video_candidates}
    for u in raw_mp4s:
        if u not in seen_urls:
            seen_urls.add(u)
            is_720 = "720" in u or "1080" in u
            video_candidates.append(
                {
                    "key": "regex_mp4",
                    "url": u,
                    "kind": "mp4",
                    "width": None,
                    "height": None,
                    "duration_ms": None,
                    "score": 900_000_000 + (1000 if is_720 else 0),
                }
            )
    for u in raw_m3u8s:
        if u not in seen_urls:
            seen_urls.add(u)
            video_candidates.append(
                {
                    "key": "regex_hls",
                    "url": u,
                    "kind": "hls",
                    "width": None,
                    "height": None,
                    "duration_ms": None,
                    "score": 80_000_000,
                }
            )

    video_candidates.sort(key=lambda c: c["score"], reverse=True)

    # Deduplicate images preserving order; prioritize /originals/
    dedup_imgs: list[str] = []
    seen_img = set()
    for img in sorted(image_urls + raw_imgs, key=lambda s: ("/originals/" not in s, s)):
        if img not in seen_img:
            seen_img.add(img)
            dedup_imgs.append(img)

    best_video = video_candidates[0] if video_candidates else None
    return {
        "final_url": final_url,
        "pin_id": pin_id,
        "title": title,
        "description": description,
        "creator": creator,
        "media_type": "video" if best_video else ("image" if dedup_imgs else "unknown"),
        "best_video": best_video,
        "video_candidates": video_candidates,
        "best_image": dedup_imgs[0] if dedup_imgs else None,
        "images": dedup_imgs[:10],
    }


def download_file(url: str, dest: Path, timeout: int = 60) -> Path:
    """Download a direct HTTP asset (MP4 or image) to disk."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp, open(dest, "wb") as f:
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            f.write(chunk)
    return dest


def download_hls_to_mp4(m3u8_url: str, dest: Path) -> Path:
    """Remux or transcode an HLS .m3u8 stream to MP4 using ffmpeg."""
    ffmpeg = find_binary("ffmpeg")
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg,
        "-y",
        "-user_agent",
        USER_AGENT,
        "-i",
        m3u8_url,
        "-c",
        "copy",
        "-bsf:a",
        "aac_adtstoasc",
        str(dest),
    ]
    res = run_cmd(cmd, check=False)
    if res.returncode != 0:
        # Fallback re-encode if stream copy fails
        run_cmd(
            [
                ffmpeg,
                "-y",
                "-user_agent",
                USER_AGENT,
                "-i",
                m3u8_url,
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                str(dest),
            ]
        )
    return dest


def extract_audio_tracks(video_path: Path, out_dir: Path) -> dict[str, Optional[str]]:
    """Extract WAV (for analysis/editing) and AAC/MP3 (optional) if video has an audio stream."""
    probe = summarize_probe(ffprobe_json(video_path))
    if not probe.get("has_audio"):
        return {"wav": None, "aac": None}

    ffmpeg = find_binary("ffmpeg")
    wav_path = out_dir / "audio.wav"
    aac_path = out_dir / "audio.m4a"

    run_cmd([ffmpeg, "-y", "-i", str(video_path), "-vn", "-acodec", "pcm_s16le", "-ar", "44100", str(wav_path)])
    run_cmd([ffmpeg, "-y", "-i", str(video_path), "-vn", "-c:a", "aac", "-b:a", "192k", str(aac_path)])
    return {"wav": str(wav_path), "m4a": str(aac_path)}


def extract_storyboard(video_path: Path, out_dir: Path, num_frames: int = 12) -> dict[str, Any]:
    """Extract evenly spaced PNG frames and a tiled contact_sheet.jpg using ffmpeg."""
    ffmpeg = find_binary("ffmpeg")
    probe = summarize_probe(ffprobe_json(video_path))
    duration = probe.get("duration_sec") or 1.0
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    fps_val = max(num_frames / max(duration, 0.5), 0.2)
    run_cmd(
        [
            ffmpeg,
            "-y",
            "-i",
            str(video_path),
            "-vf",
            f"fps={fps_val:.4f},scale=540:-2",
            "-frames:v",
            str(num_frames),
            str(frames_dir / "frame_%02d.png"),
        ]
    )

    contact_sheet = out_dir / "contact_sheet.jpg"
    cols = 4
    rows = max(1, (num_frames + cols - 1) // cols)
    run_cmd(
        [
            ffmpeg,
            "-y",
            "-pattern_type",
            "glob",
            "-i",
            str(frames_dir / "frame_*.png"),
            "-vf",
            f"tile={cols}x{rows}:padding=6:color=111111",
            "-q:v",
            "3",
            str(contact_sheet),
        ],
        check=False,
    )

    frame_files = sorted(str(p) for p in frames_dir.glob("frame_*.png"))
    return {
        "frames_dir": str(frames_dir),
        "frame_count": len(frame_files),
        "frames": frame_files,
        "contact_sheet": str(contact_sheet) if contact_sheet.exists() else None,
    }


def fetch_pin(
    url: str,
    out_dir: Optional[Path] = None,
    num_frames: int = 12,
    inspect_only: bool = False,
) -> dict[str, Any]:
    """Inspect a Pinterest URL and optionally download video, audio, thumbnail, and storyboard."""
    final_url, page_html = resolve_and_fetch_html(url)
    info = parse_pinterest_html(page_html, final_url)
    pin_id = info.get("pin_id") or "pin_unknown"

    if out_dir is None:
        out_dir = Path("projects") / f"pin_{pin_id}"

    result: dict[str, Any] = {
        "input_url": url,
        **info,
        "output_dir": str(out_dir),
        "files": {},
        "probe": None,
        "storyboard": None,
    }

    if inspect_only:
        return result

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "pin_page.html").write_text(page_html, encoding="utf-8")

    # Download thumbnail/cover image if available
    if info.get("best_image"):
        ext = Path(urllib.parse.urlparse(info["best_image"]).path).suffix or ".jpg"
        thumb_path = out_dir / f"thumbnail{ext}"
        try:
            download_file(info["best_image"], thumb_path)
            result["files"]["thumbnail"] = str(thumb_path)
        except Exception as exc:
            result["thumbnail_error"] = str(exc)

    # Download video & extract audio + storyboard
    best_video = info.get("best_video")
    if best_video:
        video_path = out_dir / "video.mp4"
        if best_video["kind"] == "mp4":
            download_file(best_video["url"], video_path)
        elif best_video["kind"] == "hls":
            download_hls_to_mp4(best_video["url"], video_path)
        else:
            download_file(best_video["url"], video_path)

        result["files"]["video"] = str(video_path)
        probe = summarize_probe(ffprobe_json(video_path))
        result["probe"] = probe

        audio_files = extract_audio_tracks(video_path, out_dir)
        result["files"].update({k: v for k, v in audio_files.items() if v})

        if num_frames > 0:
            result["storyboard"] = extract_storyboard(video_path, out_dir, num_frames=num_frames)

    manifest_path = out_dir / "pin_manifest.json"
    manifest_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    result["files"]["manifest"] = str(manifest_path)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inspect a Pinterest link and retrieve its video, audio, thumbnail, and storyboard frames."
    )
    parser.add_argument("url", help="Pinterest pin URL or pin.it shortlink")
    parser.add_argument("--out", "-o", type=Path, default=None, help="Output directory (default: projects/pin_<id>)")
    parser.add_argument("--frames", "-n", type=int, default=12, help="Number of storyboard frames to extract (0 to skip)")
    parser.add_argument("--inspect-only", action="store_true", help="Only inspect metadata and stream URLs without downloading")
    args = parser.parse_args()

    try:
        res = fetch_pin(
            args.url,
            out_dir=args.out,
            num_frames=args.frames,
            inspect_only=args.inspect_only,
        )
    except urllib.error.HTTPError as exc:
        print(json.dumps({"error": f"HTTP {exc.code}: {exc.reason}", "url": args.url}, indent=2), file=sys.stderr)
        return 1
    except Exception as exc:
        print(json.dumps({"error": str(exc), "url": args.url}, indent=2), file=sys.stderr)
        return 1

    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
