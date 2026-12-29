"""Persistent local configuration for profiles, game path, and patch recovery."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path


def get_config_path() -> Path:
    """Return the path to config.json inside %APPDATA%/L4D2_Versus_Mods."""
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) if appdata else Path.home()
    return base / "L4D2_Versus_Mods" / "config.json"


@dataclass
class AppConfig:
    """Stored user preferences, profiles, and last applied mod IDs."""

    l4d2_dir: str | None = None
    last_applied_ids: list[str] = field(default_factory=list)
    profiles: dict[str, list[str]] = field(default_factory=dict)


def load_config(config_path: Path | None = None) -> AppConfig:
    """Load configuration from disk, returning defaults if missing or corrupt."""
    path = config_path or get_config_path()
    if not path.is_file():
        return AppConfig()

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return AppConfig()
        l4d2_dir = data.get("l4d2_dir")
        last_applied = data.get("last_applied_ids", [])
        profiles = data.get("profiles", {})
        return AppConfig(
            l4d2_dir=str(l4d2_dir) if isinstance(l4d2_dir, str) else None,
            last_applied_ids=[str(x) for x in last_applied] if isinstance(last_applied, list) else [],
            profiles={
                str(k): [str(m) for m in v]
                for k, v in profiles.items()
                if isinstance(v, list)
            }
            if isinstance(profiles, dict)
            else {},
        )
    except (OSError, json.JSONDecodeError):
        return AppConfig()


def save_config(config: AppConfig, config_path: Path | None = None) -> None:
    """Persist configuration to disk."""
    path = config_path or get_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "l4d2_dir": config.l4d2_dir,
        "last_applied_ids": config.last_applied_ids,
        "profiles": config.profiles,
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
