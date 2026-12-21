"""Current-user Windows Run entry. No elevated permissions or scheduled tasks."""

import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

APPROVAL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def startup_command(executable: str | None = None, *, frozen: bool | None = None) -> str:
    exe = Path(executable or sys.executable)
    is_frozen = getattr(sys, "frozen", False) if frozen is None else frozen
    if not is_frozen and exe.name.lower() == "python.exe":
        windowless = exe.with_name("pythonw.exe")
        if windowless.exists():
            exe = windowless
    arguments = (
        [str(exe), "--background"] if is_frozen else [str(exe), "-m", "clipvault", "--background"]
    )
    return subprocess.list2cmdline(arguments)


@dataclass(frozen=True)
class StartupState:
    value: str | None


class WindowsStartup:
    @property
    def available(self) -> bool:
        return sys.platform == "win32"

    def snapshot(self) -> StartupState:
        if not self.available:
            return StartupState(None)
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                value, _ = winreg.QueryValueEx(key, "ClipVault")
                return StartupState(value)
        except FileNotFoundError:
            return StartupState(None)

    def disabled_by_windows(self) -> bool:
        """Read the Explorer hint only. Windows owns this setting and its binary format."""
        if not self.available:
            return False
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APPROVAL_KEY) as key:
                data, kind = winreg.QueryValueEx(key, "ClipVault")
                return kind == winreg.REG_BINARY and data[:4] in (b"\x03\0\0\0", b"\x07\0\0\0")
        except FileNotFoundError:
            return False

    def set_enabled(self, enabled: bool) -> None:
        if not self.available:
            if enabled:
                raise OSError("Startup registration is only supported on Windows")
            return
        expected = StartupState(startup_command() if enabled else None)
        if enabled and len(expected.value.encode("utf-16-le")) > 520:
            raise OSError("The Windows Run command exceeds 260 characters")
        self.restore(expected)
        if self.snapshot() != expected:
            raise OSError("Windows did not save the startup entry")

    def restore(self, state: StartupState) -> None:
        if not self.available:
            return
        import winreg

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            if state.value is None:
                try:
                    winreg.DeleteValue(key, "ClipVault")
                except FileNotFoundError:
                    pass
            else:
                winreg.SetValueEx(key, "ClipVault", 0, winreg.REG_SZ, state.value)
