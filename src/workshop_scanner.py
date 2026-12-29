"""Scan Left 4 Dead 2 Workshop mods, extract metadata, and detect VPK conflicts."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import vpk

IGNORED_CONFLICT_FILES = {
    "addoninfo.txt",
    "addonimage.jpg",
    "addonimage.vtf",
}


@dataclass
class WorkshopMod:
    """Represents a single Workshop addon installed in left4dead2/addons/workshop."""

    mod_id: str
    title: str
    author: str
    vpk_path: Path
    thumb_path: Path | None
    size_mb: float
    has_scripts: bool = False
    has_models: bool = False


@dataclass
class VpkConflict:
    """Represents an internal file path modified by two or more selected mods."""

    file_path: str
    winner: WorkshopMod
    overridden: list[WorkshopMod]


def _parse_addon_info(text: str) -> tuple[str | None, str | None]:
    """Extract addontitle and addonauthor from KeyValues addoninfo.txt content."""
    title = None
    author = None

    title_match = re.search(r'"?addontitle"?\s+"([^"]*)"', text, re.IGNORECASE)
    if title_match:
        title = title_match.group(1).strip() or None

    author_match = re.search(r'"?addonauthor"?\s+"([^"]*)"', text, re.IGNORECASE)
    if author_match:
        author = author_match.group(1).strip() or None

    return title, author


def _read_vpk_metadata(vpk_path: Path) -> tuple[str | None, str | None, bool, bool]:
    """Read addoninfo.txt and inspect entry prefixes for scripts/models inside a VPK."""
    title: str | None = None
    author: str | None = None
    has_scripts = False
    has_models = False

    try:
        pak = vpk.open(str(vpk_path))
        for entry_name in pak:
            normalized = entry_name.replace("\\", "/").lstrip("/").lower()
            if normalized == "addoninfo.txt":
                raw_bytes = pak[entry_name].read()
                text = raw_bytes.decode("utf-8", errors="replace")
                title, author = _parse_addon_info(text)
            elif normalized.startswith("scripts/") or normalized.startswith("vscripts/"):
                has_scripts = True
            elif normalized.startswith("models/"):
                has_models = True
    except Exception:
        pass

    return title, author, has_scripts, has_models


def scan_workshop_mods(l4d2_dir: Path) -> list[WorkshopMod]:
    """Scan left4dead2/addons/workshop for .vpk mods and return them sorted by title."""
    workshop_dir = l4d2_dir / "left4dead2" / "addons" / "workshop"
    if not workshop_dir.is_dir():
        return []

    mods: list[WorkshopMod] = []
    for vpk_file in workshop_dir.glob("*.vpk"):
        mod_id = vpk_file.stem
        # Skip multi-part chunk files like 12345_000.vpk if any exist
        if "_" in mod_id and mod_id.split("_")[-1].isdigit():
            continue

        title, author, has_scripts, has_models = _read_vpk_metadata(vpk_file)
        if not title:
            title = f"Mod #{mod_id}"
        if not author:
            author = "Autor desconocido"

        thumb_candidate = workshop_dir / f"{mod_id}.jpg"
        thumb_path = thumb_candidate if thumb_candidate.is_file() else None

        try:
            size_mb = vpk_file.stat().st_size / (1024 * 1024)
        except OSError:
            size_mb = 0.0

        mods.append(
            WorkshopMod(
                mod_id=mod_id,
                title=title,
                author=author,
                vpk_path=vpk_file,
                thumb_path=thumb_path,
                size_mb=size_mb,
                has_scripts=has_scripts,
                has_models=has_models,
            )
        )

    mods.sort(key=lambda m: m.title.lower())
    return mods


def detect_vpk_conflicts(mods: list[WorkshopMod]) -> list[VpkConflict]:
    """Detect internal files modified by more than one mod in the given ordered list."""
    file_owners: dict[str, list[WorkshopMod]] = defaultdict(list)

    for mod in mods:
        try:
            pak = vpk.open(str(mod.vpk_path))
            seen_in_mod: set[str] = set()
            for entry_name in pak:
                normalized = entry_name.replace("\\", "/").lstrip("/").lower()
                if not normalized or normalized in IGNORED_CONFLICT_FILES:
                    continue
                if normalized not in seen_in_mod:
                    seen_in_mod.add(normalized)
                    file_owners[normalized].append(mod)
        except Exception:
            continue

    conflicts: list[VpkConflict] = []
    for file_path, owners in sorted(file_owners.items()):
        if len(owners) > 1:
            conflicts.append(
                VpkConflict(
                    file_path=file_path,
                    winner=owners[0],
                    overridden=owners[1:],
                )
            )
    return conflicts
