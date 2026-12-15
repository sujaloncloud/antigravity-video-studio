"""Unit and integration tests for Antigravity Video Studio."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from analyze_video import analyze_video
from audio_master import assemble_stems, master_voice, mux_video_audio
from check_render import check_render
from layout_study import study_frames
from media_utils import find_binary, run_cmd
from new_project import create_project
from pin_fetch import extract_audio_tracks, extract_pin_id, extract_storyboard, parse_pinterest_html
from sfx_gen import generate_sfx
from transcribe_audio import transcribe_audio


SAMPLE_HTML = """
<!doctype html>
<html>
<head>
  <meta property="og:title" content="Kinetic SaaS Reel Reference" />
  <meta property="og:description" content="Clean motion graphics pin" />
  <meta property="og:image" content="https://i.pinimg.com/originals/aa/bb/cc/aabbcc.jpg" />
</head>
<body>
  <script id="__PWS_DATA__" type="application/json">
  {
    "props": {
      "initialReduxState": {
        "pins": {
          "1092826665860982336": {
            "title": "Kinetic SaaS Reel",
            "pinner": {"username": "motionlab"},
            "videos": {
              "video_list": {
                "V_720P": {
                  "url": "https://v1.pinimg.com/videos/mc/720p/12/34/56/123456.mp4",
                  "width": 720,
                  "height": 1280,
                  "duration": 15000
                },
                "V_HLSV4": {
                  "url": "https://v1.pinimg.com/videos/iht/hls/12/34/56/123456.m3u8",
                  "width": 720,
                  "height": 1280,
                  "duration": 15000
                }
              }
            }
          }
        }
      }
    }
  }
  </script>
</body>
</html>
"""


class StudioTests(unittest.TestCase):
    def test_extract_pin_id(self) -> None:
        self.assertEqual(
            extract_pin_id("https://www.pinterest.com/pin/1092826665860982336/"),
            "1092826665860982336",
        )
        self.assertEqual(
            extract_pin_id("https://www.pinterest.com/pin/motion-reel--9876543210/"),
            "9876543210",
        )

    def test_parse_pinterest_html_prefers_mp4(self) -> None:
        parsed = parse_pinterest_html(
            SAMPLE_HTML,
            "https://www.pinterest.com/pin/1092826665860982336/",
        )
        self.assertEqual(parsed["pin_id"], "1092826665860982336")
        self.assertEqual(parsed["media_type"], "video")
        self.assertEqual(parsed["creator"], "motionlab")
        self.assertEqual(parsed["best_video"]["kind"], "mp4")
        self.assertIn("720p", parsed["best_video"]["url"])
        self.assertEqual(parsed["best_image"], "https://i.pinimg.com/originals/aa/bb/cc/aabbcc.jpg")

    def test_ffmpeg_pipeline_end_to_end(self) -> None:
        ffmpeg = find_binary("ffmpeg")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            sample_mp4 = tmp_dir / "sample.mp4"
            run_cmd(
                [
                    ffmpeg,
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=c=0x1e293b:s=360x640:d=2",
                    "-f",
                    "lavfi",
                    "-i",
                    "sine=frequency=440:duration=2",
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    "-shortest",
                    str(sample_mp4),
                ]
            )

            ingest_dir = tmp_dir / "ingest"
            ingest_dir.mkdir()
            audio_out = extract_audio_tracks(sample_mp4, ingest_dir)
            self.assertTrue(Path(audio_out["wav"]).exists())
            self.assertTrue(Path(audio_out["m4a"]).exists())

            storyboard = extract_storyboard(sample_mp4, ingest_dir, num_frames=4)
            self.assertEqual(storyboard["frame_count"], 4)
            self.assertTrue(Path(storyboard["contact_sheet"]).exists())

            study = analyze_video(sample_mp4, tmp_dir / "study", fps=2.0)
            self.assertTrue(study["probe"]["has_video"])
            self.assertTrue(study["probe"]["has_audio"])

            layout = study_frames(Path(storyboard["frames_dir"]), out_json=tmp_dir / "layout.json")
            self.assertEqual(layout["frame_count"], 4)

            transcript = transcribe_audio(Path(audio_out["wav"]), out_json=tmp_dir / "transcript.json")
            self.assertGreater(transcript["duration_sec"], 1.5)

            sfx_files = generate_sfx("all", tmp_dir / "sfx")
            self.assertEqual(len(sfx_files), 5)

            mastered = master_voice(Path(audio_out["wav"]), tmp_dir / "mastered.wav")
            self.assertTrue(mastered.exists())

            stems_json = tmp_dir / "stems.json"
            stems_json.write_text(json.dumps([{"start": 0.1, "path": audio_out["wav"]}]))
            assembled = assemble_stems(stems_json, 2.0, tmp_dir / "assembled.wav")
            self.assertTrue(assembled.exists())

            final_mp4 = mux_video_audio(
                sample_mp4,
                tmp_dir / "final.mp4",
                voice=mastered,
                music=Path(audio_out["wav"]),
            )
            self.assertTrue(final_mp4.exists())

            qa = check_render(final_mp4, tmp_dir / "qa", num_frames=4)
            self.assertTrue(qa["passed"])

    def test_new_project_scaffolds_remotion(self) -> None:
        proj = create_project("test-unit-cleanup")
        try:
            self.assertTrue((proj / "remotion" / "package.json").exists())
            self.assertTrue((proj / "remotion" / "src" / "MainVideo.tsx").exists())
            self.assertTrue((proj / "remotion" / "src" / "components" / "MotionPrimitives.tsx").exists())
        finally:
            import shutil

            shutil.rmtree(proj, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
