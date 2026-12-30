import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workstation"))
import setup as s  # noqa: E402


class Sessions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.groups = {
            "System": ["Packages"],
            "Data": ["a", "b"],
            "Workspace": ["Settings", "Library"],
            "Cleanup": ["Remove duplicates"],
        }

    def test_overlap_partial_failure_and_cleanup(self):
        pair = threading.Barrier(2, timeout=3)
        seen = []

        def execute(key):
            seen.append(key)
            if key in ("a", "b"):
                pair.wait()
            if key == "a":
                raise SystemExit("test failure")

        tracker = s.jobs.Progress(self.data, "demo", self.groups)
        self.assertFalse(tracker.execute(execute, ["a", "b"], 2, lambda: None))
        self.assertEqual(seen[0], "Packages")
        self.assertEqual(seen[-2:], ["Settings", "Library"])
        self.assertNotIn("Remove duplicates", seen)
        state = json.loads((self.data / "status.json").read_text())
        self.assertEqual(state["errors"], {"a": "test failure"})
        self.assertIn("b", state["done"])
        self.assertEqual(s.jobs.status(self.data), 1)

    def test_prerequisite_failure(self):
        tracker = s.jobs.Progress(self.data, "demo", self.groups)

        def fail(key):
            raise OSError("no mirror")

        self.assertFalse(tracker.execute(fail, ["a", "b"], 1, lambda: None))
        self.assertEqual(tracker.state["errors"], {"Packages": "no mirror"})
        self.assertFalse(tracker.state["done"])

    def test_interrupted(self):
        tracker = s.jobs.Progress(self.data, "demo", self.groups)
        tracker.save()
        self.assertEqual(s.jobs.status(self.data), 1)

    def test_wsl(self):
        env = {**os.environ, "WSL_INTEROP": "/run/WSL/demo", "DISPLAY": ":0"}
        plan = subprocess.check_output(
            [ROOT / "install.sh", "--dry-run"], env=env, text=True
        )
        self.assertIn("WSL", plan)
        self.assertIn("server", plan)
        self.assertNotIn("xdg-utils", plan)
        with patch.object(
            s.platform, "release", return_value="5.15.0-microsoft-standard-WSL2"
        ):
            self.assertTrue(s.wsl({}))

    def test_arm64(self):
        for machine in ["aarch64", "arm64"]:
            with patch.object(s.platform, "machine", return_value=machine):
                self.assertEqual(
                    s.github_apps.asset_name("{arch}-{goarch}", "v2"), "aarch64-arm64"
                )
                self.assertEqual(
                    s.github_apps.asset_template(
                        {"asset": "other", "asset_arm64": "arm"}
                    ),
                    "arm",
                )

    def test_appearance(self):
        home = self.data
        folder = home / "snap/firefox/common/.mozilla/firefox/test.default"
        folder.mkdir(parents=True)
        prefs = folder / "prefs.js"
        original = 'user_pref("browser.startup.homepage", "about:blank");'
        prefs.write_text(original)
        user = folder / "user.js"
        user.write_text("// keep")
        (home / "index.html").write_text("home")
        (home / "launcher.json").write_text("{}")
        (home / "Pictures/kaliConfig").mkdir(parents=True)
        with (
            patch.object(s.wallpapers, "render"),
            patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "", "I3SOCK": ""}),
        ):
            for name in ("tide", "orbit"):
                s.desktop.appearance(home, home, name)
            self.assertEqual(user.read_text().count("browser.startup.homepage"), 1)
            prefs.write_text(user.read_text())
            s.desktop.appearance(home, home, "restore")
            self.assertEqual(user.read_text(), "// keep")
            self.assertIn(original, prefs.read_text())
            self.assertFalse((home / "theme-enabled").exists())
