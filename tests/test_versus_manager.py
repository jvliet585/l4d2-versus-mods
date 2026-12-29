"""Unit tests for config_manager, versus_manager, and workshop_scanner."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import vpk

from src.config_manager import AppConfig, load_config, save_config
from src.versus_manager import (
    apply_versus_mods,
    get_active_mod_ids,
    restore_original,
)
from src.workshop_scanner import (
    WorkshopMod,
    _parse_addon_info,
    detect_vpk_conflicts,
    scan_workshop_mods,
)

SAMPLE_GAMEINFO = """"GameInfo"
{
\tgame\t"Left 4 Dead 2"
\tFileSystem
\t{
\t\tSearchPaths
\t\t{
\t\t\tGame\t\t\t\tupdate
\t\t\tGame\t\t\t\tleft4dead2_dlc3
\t\t\tGame\t\t\t\t|gameinfo_path|
\t\t\tGame\t\t\t\thl2
\t\t}
\t}
}
"""


def _build_test_vpk(target_path: Path, files: dict[str, bytes]) -> None:
    """Create a valid VPK file on disk from a mapping of relative paths -> bytes."""
    with tempfile.TemporaryDirectory() as src_dir:
        src_root = Path(src_dir)
        for rel_path, content in files.items():
            full = src_root / rel_path
            full.parent.mkdir(parents=True, exist_ok=True)
            full.write_bytes(content)
        pak = vpk.new(str(src_root))
        pak.save(str(target_path))


class VersusManagerTests(unittest.TestCase):
    def test_parse_addon_info(self) -> None:
        raw = '''"AddonInfo"
{
    addonSteamAppID "550"
    addontitle "HD Weapons Pack"
    addonauthor "Modder123"
}'''
        title, author = _parse_addon_info(raw)
        self.assertEqual(title, "HD Weapons Pack")
        self.assertEqual(author, "Modder123")

    def test_config_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = AppConfig(
                l4d2_dir="C:\\Games\\L4D2",
                last_applied_ids=["111", "222"],
                profiles={"Torneo": ["111"], "Skins": ["111", "222"]},
            )
            save_config(cfg, cfg_path)
            loaded = load_config(cfg_path)
            self.assertEqual(loaded.l4d2_dir, "C:\\Games\\L4D2")
            self.assertEqual(loaded.last_applied_ids, ["111", "222"])
            self.assertEqual(loaded.profiles, {"Torneo": ["111"], "Skins": ["111", "222"]})

    def test_scan_flags_and_vpk_conflicts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workshop = root / "left4dead2" / "addons" / "workshop"
            workshop.mkdir(parents=True)

            _build_test_vpk(
                workshop / "1001.vpk",
                {
                    "addoninfo.txt": b'"AddonInfo" { addontitle "Alpha Mod" addonauthor "Alice" }',
                    "scripts/vscripts/test.nut": b"// script",
                    "materials/vgui/hud.vmt": b"vmt1",
                },
            )
            _build_test_vpk(
                workshop / "1002.vpk",
                {
                    "addoninfo.txt": b'"AddonInfo" { addontitle "Beta Mod" addonauthor "Bob" }',
                    "models/weapons/rifle.mdl": b"mdl",
                    "materials/vgui/hud.vmt": b"vmt2",
                },
            )

            mods = scan_workshop_mods(root)
            self.assertEqual(len(mods), 2)
            self.assertEqual(mods[0].title, "Alpha Mod")
            self.assertTrue(mods[0].has_scripts)
            self.assertFalse(mods[0].has_models)

            self.assertEqual(mods[1].title, "Beta Mod")
            self.assertFalse(mods[1].has_scripts)
            self.assertTrue(mods[1].has_models)

            conflicts = detect_vpk_conflicts(mods)
            self.assertEqual(len(conflicts), 1)
            self.assertEqual(conflicts[0].file_path, "materials/vgui/hud.vmt")
            self.assertEqual(conflicts[0].winner.mod_id, "1001")
            self.assertEqual([m.mod_id for m in conflicts[0].overridden], ["1002"])

    def test_apply_and_restore_cycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            l4d2_sub = root / "left4dead2"
            workshop = l4d2_sub / "addons" / "workshop"
            workshop.mkdir(parents=True)
            (root / "left4dead2.exe").write_bytes(b"MZ")
            gameinfo = l4d2_sub / "gameinfo.txt"
            gameinfo.write_text(SAMPLE_GAMEINFO, encoding="utf-8")

            vpk_a = workshop / "111222.vpk"
            vpk_b = workshop / "333444.vpk"
            vpk_a.write_bytes(b"FAKE_VPK_A")
            vpk_b.write_bytes(b"FAKE_VPK_B")

            mods = [
                WorkshopMod("111222", "Mod A", "Author A", vpk_a, None, 0.1),
                WorkshopMod("333444", "Mod B", "Author B", vpk_b, None, 0.1),
            ]

            count = apply_versus_mods(root, mods)
            self.assertEqual(count, 2)
            self.assertTrue((l4d2_sub / "gameinfo.txt.bak").is_file())
            self.assertEqual(get_active_mod_ids(root), {"111222", "333444"})
            self.assertTrue((root / "versus_mods" / "111222" / "pak01_dir.vpk").is_file())
            self.assertTrue((root / "versus_mods" / "333444" / "pak01_dir.vpk").is_file())

            count2 = apply_versus_mods(root, [mods[0]])
            self.assertEqual(count2, 1)
            self.assertEqual(get_active_mod_ids(root), {"111222"})
            self.assertFalse((root / "versus_mods" / "333444").exists())

            restore_original(root)
            self.assertEqual(get_active_mod_ids(root), set())
            self.assertFalse((l4d2_sub / "gameinfo.txt.bak").exists())
            self.assertFalse((root / "versus_mods").exists())
            self.assertEqual(gameinfo.read_text(encoding="utf-8"), SAMPLE_GAMEINFO)


if __name__ == "__main__":
    unittest.main()
