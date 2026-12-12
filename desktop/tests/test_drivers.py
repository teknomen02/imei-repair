import tempfile
import unittest
from pathlib import Path

from old_gsm_tools.drivers import DRIVER_SOURCES, validate_inf_file


class DriverTests(unittest.TestCase):
    def test_catalog_contains_major_platforms(self):
        keys = {source.key for source in DRIVER_SOURCES}
        self.assertTrue(
            {"android", "mediatek", "qualcomm", "unisoc", "samsung", "xiaomi"}
            <= keys
        )

    def test_accepts_inf_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "driver.inf"
            path.write_text("[Version]\n", encoding="utf-8")
            self.assertEqual(validate_inf_file(str(path)), path)

    def test_rejects_non_inf_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "driver.exe"
            path.write_text("test", encoding="utf-8")
            with self.assertRaises(ValueError):
                validate_inf_file(str(path))


if __name__ == "__main__":
    unittest.main()
