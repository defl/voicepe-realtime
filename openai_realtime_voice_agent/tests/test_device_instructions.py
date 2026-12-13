"""devices[].extra_instructions reaches only its own device."""
import json
import unittest

from app.device_config import DeviceDirectory


class TestDeviceInstructions(unittest.TestCase):
    def test_each_device_has_its_own(self):
        d = DeviceDirectory.from_json(json.dumps([
            {"name": "hallway", "extra_instructions": "You are in the hallway."}, {"name": "study"}]))
        self.assertEqual(d.get("HALLWAY").extra_instructions, "You are in the hallway.")
        self.assertIsNone(d.get("study").extra_instructions)


if __name__ == "__main__":
    unittest.main()
