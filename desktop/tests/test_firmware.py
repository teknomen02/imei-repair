import hashlib
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from old_gsm_tools.firmware import inspect_firmware


class FirmwareInspectionTests(unittest.TestCase):
    def test_inspects_zip_firmware(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "firmware.zip"
            with ZipFile(path, "w") as archive:
                archive.writestr("boot.img", b"firmware")
            inspection = inspect_firmware(str(path))
            self.assertEqual(inspection.format, "ZIP / üretici paketi")
            self.assertIn("boot.img", inspection.entries)
            self.assertEqual(inspection.sha256, hashlib.sha256(path.read_bytes()).hexdigest())

    def test_rejects_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            inspect_firmware("/missing/firmware.zip")

    def test_rejects_invalid_zip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.zip"
            path.write_text("not a zip", encoding="utf-8")
            with self.assertRaises(ValueError):
                inspect_firmware(str(path))


if __name__ == "__main__":
    unittest.main()
