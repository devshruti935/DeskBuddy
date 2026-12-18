"""Opt-in launch at Windows sign-in for the current user."""

import sys
from pathlib import Path
from subprocess import list2cmdline


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "Desktop Buddy"


def _command() -> str:
    root = Path(__file__).resolve().parents[1]
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    launcher = root / "launch_desktop_buddy.py"
    if not pythonw.is_file() or not launcher.is_file():
        raise OSError("Desktop Buddy's launcher could not be found.")
    command = list2cmdline([str(pythonw), str(launcher)])
    if len(command) > 260:
        raise OSError("Move Desktop Buddy to a shorter path before enabling startup.")
    return command


def startup_enabled() -> bool:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, kind = winreg.QueryValueEx(key, VALUE_NAME)
            return kind == winreg.REG_SZ and bool(value)
    except FileNotFoundError:
        return False


def set_startup_enabled(enabled: bool):
    import winreg

    if enabled:
        command = _command()
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, access=winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, command)
    else:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, access=winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, VALUE_NAME)
        except FileNotFoundError:
            pass
