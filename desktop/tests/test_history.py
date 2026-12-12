import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from old_gsm_tools.history import load_history, record_operation


class OperationHistoryTests(unittest.TestCase):
    def test_records_and_loads_events(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            with patch("old_gsm_tools.history.history_path", return_value=path):
                recorded = record_operation("Device scan", "1 device")
                self.assertEqual(load_history(), [recorded])

    def test_rejects_malformed_history(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.json"
            path.write_text('[{"operation":"missing fields"}]', encoding="utf-8")
            with patch("old_gsm_tools.history.history_path", return_value=path):
                with self.assertRaises(ValueError):
                    load_history()


if __name__ == "__main__":
    unittest.main()
