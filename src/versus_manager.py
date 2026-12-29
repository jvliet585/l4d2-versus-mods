"""Manage gameinfo.txt and versus_mods folder to enable/disable Workshop mods in Versus."""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

from src.workshop_scanner import WorkshopMod

VERSUS_FOLDER_NAME = "versus_mods"
START_MARKER = "// [L4D2-VERSUS-MODS-START]"
END_MARKER = "// [L4D2-VERSUS-MODS-END]"


def _gameinfo_path(l4d2_dir: Path) -> Path:
    return l4d2_dir / "left4dead2" / "gameinfo.txt"


def _backup_path(l4d2_dir: Path) -> Path:
    return l4d2_dir / "left4dead2" / "gameinfo.txt.bak"


def _versus_root(l4d2_dir: Path) -> Path:
    return l4d2_dir / VERSUS_FOLDER_NAME


def ensure_backup(l4d2_dir: Path) -> None:
    """Create gameinfo.txt.bak if it does not already exist."""
    gameinfo = _gameinfo_path(l4d2_dir)
    backup = _backup_path(l4d2_dir)
    if gameinfo.is_file() and not backup.exists():
        shutil.copy2(gameinfo, backup)


def get_active_mod_ids(l4d2_dir: Path) -> set[str]:
    """Return the set of Workshop mod IDs currently registered in gameinfo.txt."""
    gameinfo = _gameinfo_path(l4d2_dir)
    if not gameinfo.is_file():
        return set()

    text = gameinfo.read_text(encoding="utf-8", errors="ignore")
    pattern = re.compile(rf"Game\s+{VERSUS_FOLDER_NAME}/([^\s]+)", re.IGNORECASE)
    return {match.group(1).strip() for match in pattern.finditer(text)}


def _strip_existing_markers(text: str) -> str:
    """Remove any previously injected versus_mods block from gameinfo.txt."""
    block_pattern = re.compile(
        rf"[ \t]*{re.escape(START_MARKER)}.*?{re.escape(END_MARKER)}[ \t]*\r?\n?",
        re.DOTALL,
    )
    cleaned = block_pattern.sub("", text)
    # Also remove any stray versus_mods lines if edited manually
    stray_pattern = re.compile(
        rf"^[ \t]*Game\s+{VERSUS_FOLDER_NAME}/[^\r\n]+\r?\n?",
        re.MULTILINE | re.IGNORECASE,
    )
    return stray_pattern.sub("", cleaned)


def _inject_search_paths(text: str, mod_ids: list[str]) -> str:
    """Insert Game versus_mods/<id> entries at the top of SearchPaths."""
    cleaned = _strip_existing_markers(text)
    if not mod_ids:
        return cleaned

    search_paths_match = re.search(r"(SearchPaths\s*\{[ \t]*\r?\n)", cleaned, re.IGNORECASE)
    if not search_paths_match:
        raise ValueError("No se encontró la sección 'SearchPaths' en gameinfo.txt.")

    lines = [f"\t\t{START_MARKER}"]
    for mod_id in mod_ids:
        lines.append(f"\t\tGame\t\t\t\t{VERSUS_FOLDER_NAME}/{mod_id}")
    lines.append(f"\t\t{END_MARKER}")
    injection = "\n".join(lines) + "\n"

    insert_pos = search_paths_match.end()
    return cleaned[:insert_pos] + injection + cleaned[insert_pos:]


def _link_or_copy(src: Path, dst: Path) -> None:
    """Create a hardlink when possible (instant, 0 extra space), falling back to copy."""
    if dst.exists():
        try:
            if os.path.samefile(src, dst):
                return
        except OSError:
            pass
        dst.unlink()

    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def apply_versus_mods(l4d2_dir: Path, selected_mods: list[WorkshopMod]) -> int:
    """Enable the selected Workshop mods for Versus and return the count applied."""
    gameinfo = _gameinfo_path(l4d2_dir)
    if not gameinfo.is_file():
        raise FileNotFoundError(f"No se encontró gameinfo.txt en {gameinfo}")

    ensure_backup(l4d2_dir)

    versus_root = _versus_root(l4d2_dir)
    if not selected_mods:
        restore_original(l4d2_dir)
        return 0

    versus_root.mkdir(parents=True, exist_ok=True)
    selected_ids = {m.mod_id for m in selected_mods}

    # Remove folders for mods no longer selected
    for child in versus_root.iterdir():
        if child.is_dir() and child.name not in selected_ids:
            shutil.rmtree(child, ignore_errors=True)

    # Prepare folder + pak01_dir.vpk for each selected mod
    ordered_ids: list[str] = []
    for mod in selected_mods:
        mod_dir = versus_root / mod.mod_id
        mod_dir.mkdir(parents=True, exist_ok=True)
        dst_vpk = mod_dir / "pak01_dir.vpk"
        _link_or_copy(mod.vpk_path, dst_vpk)
        ordered_ids.append(mod.mod_id)

    original_text = gameinfo.read_text(encoding="utf-8", errors="ignore")
    updated_text = _inject_search_paths(original_text, ordered_ids)
    gameinfo.write_text(updated_text, encoding="utf-8")

    return len(ordered_ids)


def restore_original(l4d2_dir: Path) -> None:
    """Restore original gameinfo.txt and remove the versus_mods directory."""
    gameinfo = _gameinfo_path(l4d2_dir)
    backup = _backup_path(l4d2_dir)

    if backup.is_file():
        shutil.copy2(backup, gameinfo)
        backup.unlink()
    elif gameinfo.is_file():
        text = gameinfo.read_text(encoding="utf-8", errors="ignore")
        gameinfo.write_text(_strip_existing_markers(text), encoding="utf-8")

    versus_root = _versus_root(l4d2_dir)
    if versus_root.exists():
        shutil.rmtree(versus_root, ignore_errors=True)
