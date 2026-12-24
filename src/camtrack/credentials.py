"""Camera credentials, stored as Windows user environment variables."""
import os
import sys
from dataclasses import dataclass, field

USER_VAR = "CAMERA_USER"
PASSWORD_VAR = "CAMERA_PASSWORD"


@dataclass(frozen=True)
class Credentials:
    user: str
    password: str = field(repr=False)  # never leak through logs or tracebacks


def _read(name: str) -> str | None:
    """Read the saved user variable; a running process does not see later changes."""
    if sys.platform == "win32":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
                return winreg.QueryValueEx(key, name)[0]
        except FileNotFoundError:
            pass
    return os.environ.get(name)


def load() -> Credentials | None:
    password = _read(PASSWORD_VAR)
    return Credentials(_read(USER_VAR) or "admin", password) if password else None


def save(user: str, password: str) -> None:
    if sys.platform != "win32":
        raise RuntimeError("Saving credentials is only supported on Windows")
    import ctypes
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, USER_VAR, 0, winreg.REG_SZ, user)
        winreg.SetValueEx(key, PASSWORD_VAR, 0, winreg.REG_SZ, password)
    # Tell Explorer to refresh so new terminals see the variables.
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x1A, 0, "Environment", 2, 1000, None)
