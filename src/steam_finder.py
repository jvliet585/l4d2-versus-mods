"""Locate the Left 4 Dead 2 installation directory and check process state."""

from __future__ import annotations

import os
import re
import subprocess
import winreg
from pathlib import Path


def is_valid_l4d2_dir(path: Path | str | None) -> bool:
    """Return True if path points to a valid Left 4 Dead 2 root folder."""
    if not path:
        return False
    p = Path(path)
    return (p / "left4dead2.exe").is_file() and (p / "left4dead2" / "gameinfo.txt").is_file()


def _get_steam_path_from_registry() -> Path | None:
    """Read Steam installation path from Windows Registry."""
    registry_targets = [
        (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath"),
    ]
    for hive, subkey, value_name in registry_targets:
        try:
            with winreg.OpenKey(hive, subkey) as key:
                value, _ = winreg.QueryValueEx(key, value_name)
                if value:
                    candidate = Path(value)
                    if candidate.exists():
                        return candidate
        except OSError:
            continue
    return None


def _parse_library_folders(steam_path: Path) -> list[Path]:
    """Parse Steam's libraryfolders.vdf to discover all library roots."""
    libraries = [steam_path]
    vdf_path = steam_path / "steamapps" / "libraryfolders.vdf"
    if not vdf_path.is_file():
        return libraries

    try:
        content = vdf_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return libraries

    for match in re.finditer(r'"path"\s+"([^"]+)"', content, re.IGNORECASE):
        raw_path = match.group(1).replace("\\\\", "\\")
        lib_path = Path(raw_path)
        if lib_path.exists() and lib_path not in libraries:
            libraries.append(lib_path)

    return libraries


def find_l4d2_dir() -> Path | None:
    """Attempt to automatically locate the Left 4 Dead 2 root directory."""
    candidates: list[Path] = []

    steam_path = _get_steam_path_from_registry()
    if steam_path:
        for lib in _parse_library_folders(steam_path):
            candidates.append(lib / "steamapps" / "common" / "Left 4 Dead 2")

    # Common fallback paths across drives
    for drive in ("C:", "D:", "E:", "F:"):
        candidates.extend([
            Path(f"{drive}\\Program Files (x86)\\Steam\\steamapps\\common\\Left 4 Dead 2"),
            Path(f"{drive}\\Steam\\steamapps\\common\\Left 4 Dead 2"),
            Path(f"{drive}\\SteamLibrary\\steamapps\\common\\Left 4 Dead 2"),
        ])

    for candidate in candidates:
        if is_valid_l4d2_dir(candidate):
            return candidate

    return None


def is_l4d2_running() -> bool:
    """Return True if left4dead2.exe is currently running."""
    try:
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        result = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq left4dead2.exe", "/NH"],
            capture_output=True,
            text=True,
            creationflags=creationflags,
            timeout=5,
        )
        return "left4dead2.exe" in result.stdout.lower()
    except (OSError, subprocess.SubprocessError):
        return False
