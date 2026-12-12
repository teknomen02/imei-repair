import os
import tempfile
import unittest
from pathlib import Path

from old_gsm_tools.commands import CommandRunner
from old_gsm_tools.models import DeviceMode


class CommandRunnerTests(unittest.TestCase):
    def test_finds_bundled_tool(self):
        with tempfile.TemporaryDirectory() as directory:
            bundled = Path(directory)
            tool_name = "adb.exe" if os.name == "nt" else "adb"
            tool = bundled / tool_name
            tool.touch()
            self.assertEqual(CommandRunner._find_tool("adb", bundled), str(tool))

    def test_parse_adb_devices(self):
        output = (
            "List of devices attached\n"
            "R58M123 device usb:1-1 product:test model:Test\n"
            "emulator-5554 offline transport_id:1\n"
        )
        devices = CommandRunner._parse_adb_devices(output)
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0].identifier, "R58M123")
        self.assertEqual(devices[0].mode, DeviceMode.ADB)
        self.assertEqual(devices[0].state, "device")
        self.assertEqual(devices[0].product, "test")
        self.assertEqual(devices[0].model, "Test")

    def test_parse_fastboot_devices(self):
        output = "ABC123 fastboot\n"
        devices = CommandRunner._parse_fastboot_devices(output)
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0].identifier, "ABC123")
        self.assertEqual(devices[0].mode, DeviceMode.FASTBOOT)


if __name__ == "__main__":
    unittest.main()
