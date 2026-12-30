import os
import json
import sys
import tempfile
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workstation"))
import setup as s  # noqa: E402


class MenusAndUpdates(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.data = self.home / ".local/share/kaliconfig"
        self.data.mkdir(parents=True)
        env = patch.dict(
            os.environ,
            {
                "HOME": str(self.home),
                "XDG_CURRENT_DESKTOP": "GNOME",
                "XDG_CONFIG_HOME": "",
                "XDG_DATA_HOME": "",
            },
        )
        env.start()
        self.addCleanup(env.stop)

    def test_native_menu(self):
        groups = {"Data": s.CATALOG["Data"], "Development": s.CATALOG["Development"]}
        path = self.home / ".config/menus/gnome-applications.menu"
        path.parent.mkdir(parents=True)
        path.write_text("custom")
        for _ in range(2):
            s.gnome_menu.generate(self.home, self.data, groups)
        self.assertEqual(
            path.with_suffix(".menu.before-kaliconfig").read_text(), "custom"
        )
        self.assertEqual(
            [x.text for x in ET.parse(path).findall("./Layout/Menuname")],
            ["Data", "Development", "Other Apps"],
        )
        app = self.home / ".local/share/applications/kaliconfig-app-jq.desktop"
        self.assertIn("OnlyShowIn=GNOME;", app.read_text())
        self.assertIn("Comment=Format and filter JSON", app.read_text())
        del groups["Data"]
        s.gnome_menu.generate(self.home, self.data, groups)
        self.assertFalse(app.exists())

    def test_xfce_removes_only_previous_shortcuts(self):
        apps = self.home / ".local/share/applications"
        apps.mkdir()
        old = apps / "kaliconfig-All.desktop"
        old.write_text(
            f'Name=kaliConfig · Applications\nExec=/usr/bin/python3 "{self.data}/launcher.py" All\n'
        )
        custom = apps / "kaliconfig-Desktop.desktop"
        custom.write_text("custom")
        with (
            patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "XFCE"}),
            patch.multiple(s, HOME=self.home, DATA=self.data),
        ):
            s.publish("kali / desktop", {"jq": "1"})
        self.assertFalse(old.exists())
        self.assertEqual(custom.read_text(), "custom")
        self.assertFalse((self.home / ".config/menus").exists())
        self.assertFalse((self.data / "launcher.py").exists())

    def test_saved_choices(self):
        s.updates.remember(self.data, "desktop", ["Data"], ["jq", "obsidian"])
        s.updates.remember(self.data, "server", [], ["ruff", "removed"])
        mode, ids = s.updates.selection(self.data, s.CATALOG, "ubuntu", False)
        self.assertEqual(mode, "desktop")
        self.assertEqual(
            set(ids.split(",")), {"obsidian", "jq", "ruff", "libimage-exiftool-perl"}
        )
        self.assertNotIn(
            "obsidian", s.updates.selection(self.data, s.CATALOG, "ubuntu", True)[1]
        )

    def test_old_inventory_dry_run(self):
        (self.data / "versions.json").write_text(json.dumps({"jq": "1"}))
        output = subprocess.check_output(
            [ROOT / "install.sh", "update", "--dry-run"], text=True
        )
        self.assertIn("jq", output)
        self.assertNotIn("ruff", output)
        self.assertFalse((self.data / "choices.json").exists())

    def test_extension_preserves_other_ids(self):
        with (
            patch.object(
                s.gnome_menu.subprocess,
                "check_output",
                side_effect=["['example']", "['another']"],
            ),
            patch.object(s.gnome_menu.subprocess, "run") as call,
        ):
            s.gnome_menu.extension("example", True)
            self.assertEqual(call.call_args_list[0].args[0][-1], "[]")
            self.assertEqual(
                call.call_args_list[1].args[0][-1], "['another', 'example']"
            )
