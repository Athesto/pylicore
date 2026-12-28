import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pylicore


class ByteRangeTests(unittest.TestCase):
    def test_single_byte_ranges(self):
        for header, expected in (
            ("bytes=-3", (7, 9)),
            ("bytes=3-", (3, 9)),
            ("bytes=2-4", (2, 4)),
            ("bytes=8-20", (8, 9)),
            ("bytes=-20", (0, 9)),
            ("bytes=10-", None),
            ("bytes=-0", None),
            ("bytes=-", None),
            ("bytes=0-1,3-4", None),
            ("bytes=4-2", None),
        ):
            with self.subTest(header=header):
                self.assertEqual(pylicore._parse_byte_range(header, 10), expected)


class BookmarkTests(unittest.TestCase):
    def test_empty_sidecar_overrides_embedded_chapters(self):
        with tempfile.TemporaryDirectory() as directory:
            video = Path(directory) / "video.mkv"
            embedded = [{"index": 1, "seconds": 0, "title": "Capítulo"}]
            with patch.object(pylicore, "_load_embedded_chapters", return_value=embedded):
                self.assertEqual(pylicore._load_chapters(video), (embedded, "embedded"))
                pylicore._write_cap_file(video.with_suffix(".cap.txt"), [])
                self.assertEqual(pylicore._load_chapters(video), ([], "cap"))


class WindowsCodecTests(unittest.TestCase):
    def test_hevc_and_opus_are_transcoded_for_webview2(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                patch.object(pylicore.sys, "platform", "win32"),
                patch.object(pylicore, "_probe_codecs", return_value=("hevc", "opus")),
                patch.object(pylicore, "_find_tool", return_value="ffmpeg"),
                patch.object(pylicore.subprocess, "run") as run,
            ):
                _, converted, error = pylicore._prepare_playable_media(root / "video.mp4", root)
            self.assertTrue(converted)
            self.assertIsNone(error)
            command = run.call_args.args[0]
            self.assertEqual(command[command.index("-c:v") + 1], "libx264")
            self.assertEqual(command[command.index("-c:a") + 1], "aac")

    def test_compatible_mp4_is_used_directly(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            video = root / "video.mp4"
            with (
                patch.object(pylicore.sys, "platform", "win32"),
                patch.object(pylicore, "_probe_codecs", return_value=("h264", "aac")),
            ):
                self.assertEqual(pylicore._prepare_playable_media(video, root), (video, False, None))


if __name__ == "__main__":
    unittest.main()
