import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workstation"))
import setup as s  # noqa: E402


class Installer(unittest.TestCase):
    def test_detect(self):
        for env, manager, expected in [
            ({}, False, "server"),
            ({}, True, "desktop"),
            ({"WAYLAND_DISPLAY": "wayland-0"}, False, "desktop"),
            ({"DISPLAY": ":1"}, False, "desktop"),
            ({"SSH_CONNECTION": "remote", "DISPLAY": ":1"}, True, "server"),
            ({"WSL_DISTRO_NAME": "Ubuntu"}, True, "server"),
        ]:
            self.assertEqual(s.detect(env, manager), expected)

    def test_selection(self):
        self.assertEqual(
            s.select("server", None, "tldr,jq", False),
            {"Terminal": ["tldr"], "Data": ["jq"]},
        )
        for tools in ("flameshot", "unknown", "-y"):
            with self.assertRaises(SystemExit):
                s.select("server", None, tools, False)

    def test_cli(self):
        def run(*args):
            return subprocess.check_output([ROOT / "install.sh", *args], text=True)

        self.assertNotIn("i3-wm", run("--dry-run", "--server"))
        self.assertIn("i3-wm", run("--dry-run", "--desktop"))
        self.assertEqual(run("--catalog"), (ROOT / "comparison.html").read_text())

    def simulate(self, distro, argv, fail=False):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            data = home / "data"
            (home / ".tmux.conf").write_text("mine")
            with (
                patch.multiple(s, HOME=home, DATA=data, BIN=home / "bin"),
                patch.object(
                    s.platform, "freedesktop_os_release", return_value={"ID": distro}
                ),
                patch.object(os, "geteuid", return_value=1000),
                patch.object(s, "virtualization", return_value="vm"),
                patch.object(s, "apt_version", return_value="1"),
                patch.object(
                    s,
                    "install_app",
                    return_value="2",
                    side_effect=RuntimeError if fail else None,
                ),
                patch.object(s.subprocess, "run"),
                patch.object(s, "run") as calls,
                patch.object(sys, "argv", ["setup", "--yes", *argv]),
            ):
                if fail:
                    with self.assertRaises(RuntimeError):
                        s.main()
                    self.assertFalse(
                        any("dpkg" in c.args for c in calls.call_args_list)
                    )
                    return
                s.main()
                with patch.object(
                    sys, "argv", ["setup", "--yes", "--server", "--tools", "jq"]
                ):
                    s.main()
                self.assertEqual(
                    (home / ".bashrc").read_text().count("kaliconfig/shell"), 1
                )
                self.assertEqual((home / ".tmux.conf").read_text(), "mine")
                self.assertIn("ruff", (data / "menu.txt").read_text())
                self.assertIn("jq", (data / "menu.txt").read_text())
                self.assertEqual(
                    (home / ".config/i3/config").exists(), "--desktop" in argv
                )
                return [c.args for c in calls.call_args_list if "dpkg" in c.args]

    def test_kali(self):
        args = ["--server", "--tools", "ruff", "--replace-kali"]
        self.assertEqual(
            self.simulate("kali", args)[-1], ("sudo", "dpkg", "--remove", "ruff")
        )
        self.assertFalse(self.simulate("kali", args[:-1]))
        self.simulate("kali", args, True)

    def test_ubuntu(self):
        self.assertFalse(
            self.simulate("ubuntu", ["--desktop", "--tools", "ruff", "--replace-kali"])
        )
