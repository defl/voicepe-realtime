"""A new voice print is used without a restart."""
import json
import os
import tempfile
import unittest
from unittest import mock

from app import voiceprint


class TestReload(unittest.TestCase):
    def test_a_print_added_later_is_seen_after_the_cache_is_dropped(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(voiceprint, "PRINTS_DIR", folder), \
                mock.patch.object(voiceprint, "_prints", None):
            self.assertEqual(voiceprint._load_prints(), {})
            with open(os.path.join(folder, "alex.json"), "w") as f:
                json.dump({"name": "alex", "embedding": [1.0, 0.0]}, f)
            self.assertEqual(voiceprint._load_prints(), {})
            voiceprint.forget_cached_prints()
            self.assertEqual(sorted(voiceprint._load_prints()), ["alex"])


if __name__ == "__main__":
    unittest.main()
