# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import encoding_detection_and_file_reading as encoding_tools


class EncodingDetectionTests(unittest.TestCase):
    def test_low_confidence_detection_falls_back_to_gb18030(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.txt"
            source.write_bytes("中文内容".encode("gb18030"))

            with patch.object(
                encoding_tools.chardet,
                "detect",
                return_value={"encoding": "windows-1252", "confidence": 0.2},
            ):
                self.assertEqual(encoding_tools.detect_encoding(source), "gb18030")


if __name__ == "__main__":
    unittest.main()
