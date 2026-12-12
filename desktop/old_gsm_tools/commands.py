from __future__ import annotations

import shutil
import subprocess
import time
import os
import re
import sys
from pathlib import Path

from .models import CommandResult, Device, DeviceMode


class ToolNotFoundError(RuntimeError):
    pass


def parse_user_packages(output: str) -> list[str]:
    package_pattern = re.compile(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+")
    packages = {
        package
        for line in output.splitlines()
        if line.startswith("package:")
        for package in (line.partition(":")[2].strip(),)
        if package_pattern.fullmatch(package)
    }
    return sorted(packages)


class CommandRunner:
    def __init__(self, adb_path: str | None = None, fastboot_path: str | None = None):
        install_root = Path(
            os.environ.get(
                "OLD_GSM_TOOLS_HOME",
                Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parents[1],
            )
        )
        bundled_tools = install_root / "platform-tools"
        self.adb_path = adb_path or self._find_tool("adb", bundled_tools)
        self.fastboot_path = fastboot_path or self._find_tool("fastboot", bundled_tools)

    @staticmethod
    def _find_tool(name: str, bundled_tools: Path) -> str | None:
        executable = bundled_tools / (f"{name}.exe" if os.name == "nt" else name)
        if executable.is_file():
            return str(executable)
        return shutil.which(name)

    def _resolve(self, tool: str, explicit_path: str | None) -> str:
        if tool == "powershell":
            path = explicit_path or shutil.which("powershell") or shutil.which("pwsh")
        elif tool == "pnputil":
            path = explicit_path or shutil.which("pnputil") or shutil.which("pnputil.exe")
        else:
            path = explicit_path or (self.adb_path if tool == "adb" else self.fastboot_path)
        if not path:
            if tool not in {"adb", "fastboot"}:
                raise ToolNotFoundError(f"{tool} bulunamadı veya bu işletim sisteminde desteklenmiyor.")
            raise ToolNotFoundError(
                f"{tool} bulunamadı. Android SDK Platform Tools'u yükleyip PATH'e ekleyin."
            )
        if not Path(path).is_file() and shutil.which(path) is None:
            raise ToolNotFoundError(f"{tool} çalıştırılabilir dosyası bulunamadı: {path}")
        return path

    def run(
        self,
        tool: str,
        arguments: tuple[str, ...],
        *,
        timeout: int = 30,
    ) -> CommandResult:
        executable = self._resolve(tool, None)
        command = (executable, *arguments)
        started = time.monotonic()
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            raise TimeoutError(f"{tool} komutu {timeout} saniye içinde tamamlanmadı.") from error

        duration_ms = round((time.monotonic() - started) * 1000)
        return CommandResult(
            command=command,
            return_code=completed.returncode,
            stdout=completed.stdout.strip(),
            stderr=completed.stderr.strip(),
            duration_ms=duration_ms,
        )

    def list_devices(self) -> list[Device]:
        devices: list[Device] = []
        errors = []
        for tool, parser in (
            ("adb", self._parse_adb_devices),
            ("fastboot", self._parse_fastboot_devices),
        ):
            try:
                result = self.run(tool, ("devices", "-l"))
            except (ToolNotFoundError, TimeoutError) as error:
                errors.append(str(error))
                continue
            if result.succeeded:
                devices.extend(parser(result.stdout))

        if not devices and len(errors) == 2:
            raise ToolNotFoundError(" ".join(errors))
        return devices

    @staticmethod
    def _parse_adb_devices(output: str) -> list[Device]:
        devices = []
        for line in output.splitlines()[1:]:
            fields = line.split()
            if len(fields) >= 2 and fields[1] != "offline":
                metadata = dict(
                    field.split(":", 1)
                    for field in fields[2:]
                    if ":" in field
                )
                devices.append(
                    Device(
                        fields[0],
                        DeviceMode.ADB,
                        fields[1],
                        product=metadata.get("product", ""),
                        model=metadata.get("model", "").replace("_", " "),
                        device_name=metadata.get("device", ""),
                    )
                )
        return devices

    @staticmethod
    def _parse_fastboot_devices(output: str) -> list[Device]:
        return [
            Device(
                fields[0],
                DeviceMode.FASTBOOT,
                "connected",
                product=next(
                    (field.partition(":")[2] for field in fields[1:] if field.startswith("product:")),
                    "",
                ),
            )
            for line in output.splitlines()
            if (fields := line.split())
        ]

    def adb_shell(self, serial: str, command: tuple[str, ...]) -> CommandResult:
        return self.run("adb", ("-s", serial, "shell", *command))

    def fastboot(self, serial: str, arguments: tuple[str, ...]) -> CommandResult:
        return self.run("fastboot", ("-s", serial, *arguments))
