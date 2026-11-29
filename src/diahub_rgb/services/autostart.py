import subprocess
import sys
from pathlib import Path


def command() -> str:
    if getattr(sys, "frozen", False):
        args = [sys.executable, "--minimized"]
    else:
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        args = [str(pythonw), "-m", "diahub_rgb", "--minimized"]
    return subprocess.list2cmdline(args)


def set_enabled(enabled: bool) -> None:
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
        if enabled:
            winreg.SetValueEx(key, "DiaHub RGB Alert", 0, winreg.REG_SZ, command())
        else:
            try:
                winreg.DeleteValue(key, "DiaHub RGB Alert")
            except FileNotFoundError:
                pass
