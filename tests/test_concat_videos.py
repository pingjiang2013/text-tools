# -*- coding: utf-8 -*-
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import concat_videos


class ConcatVideosTests(unittest.TestCase):
    def test_videos_reach_ffmpeg_in_explorer_order(self):
        expected = ["（1）.mp4", "2.mp4", "10.mkv", "a.mov", "后记.ts"]
        listed = []

        def read_list_file(cmd, check):
            list_file = Path(cmd[cmd.index("-i") + 1])
            listed.extend(
                Path(line[len("file '"):-1]).name
                for line in list_file.read_text(encoding="utf-8").splitlines()
            )

        with tempfile.TemporaryDirectory() as temp_dir:
            for name in expected + ["notes.txt"]:
                Path(temp_dir, name).touch()
            with (
                patch("concat_videos.shutil.which", return_value="ffmpeg"),
                patch("concat_videos.subprocess.run", side_effect=read_list_file),
                redirect_stdout(io.StringIO()),
            ):
                concat_videos.concat_videos(temp_dir, Path(temp_dir, "merged.mp4"))

        self.assertEqual(listed, expected)


if __name__ == "__main__":
    unittest.main()
