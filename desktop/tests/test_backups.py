import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from old_gsm_tools.backups import load_backups, record_backup


class BackupCatalogTests(unittest.TestCase):
    def test_records_hash_and_metadata_without_copying_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "modem.qcn"
            source.write_bytes(b"official-tool-backup")
            catalog = root / "catalog.json"

            record = record_backup(str(source), "QCN", catalog)

            self.assertEqual(record.sha256, hashlib.sha256(source.read_bytes()).hexdigest())
            self.assertEqual(record.category, "QCN")
            self.assertEqual(source.read_bytes(), b"official-tool-backup")
            self.assertEqual(load_backups(catalog), [record])

    def test_rejects_missing_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            catalog = Path(directory) / "catalog.json"
            with self.assertRaises(FileNotFoundError):
                record_backup(str(Path(directory) / "missing.qcn"), "QCN", catalog)

    def test_rejects_invalid_catalog(self):
        with tempfile.TemporaryDirectory() as directory:
            catalog = Path(directory) / "catalog.json"
            catalog.write_text(json.dumps({"not": "a list"}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_backups(catalog)


if __name__ == "__main__":
    unittest.main()
