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
            s.select("server", None, "tldr,jq", False, "ubuntu"),
            {"Terminal": ["tldr"], "Data": ["jq"]},
        )
        for tools in ("flameshot", "unknown", "-y"):
            with self.assertRaises(SystemExit):
                s.select("server", None, tools, False, "ubuntu")

    def test_distro_plans(self):
        import io
        from contextlib import redirect_stdout

        for distro in ("kali", "ubuntu", "debian"):
            for mode in ("server", "desktop"):
                with (
                    self.subTest(distro=distro, mode=mode),
                    patch.object(
                        s.platform,
                        "freedesktop_os_release",
                        return_value={"ID": distro},
                    ),
                    patch.object(s, "virtualization", return_value="vm"),
                    patch.object(s, "duplicates", return_value=[]),
                    patch.object(sys, "argv", ["setup", "--dry-run", "--" + mode]),
                    redirect_stdout(io.StringIO()) as output,
                ):
                    s.main()
                    plan = set(output.getvalue().split())
                    self.assertTrue({"rlwrap", "jq"} <= plan)
                    for key in ["obsidian", "flatpak", "keepassxc", "xdg-utils"]:
                        self.assertEqual(key in plan, mode == "desktop", key)
                    for key in [
                        "i3-wm",
                        "i3blocks",
                        "rofi",
                        "thunar",
                        "alacritty",
                        "flameshot",
                        "dunst",
                        "fonts-firacode",
                        "libreoffice",
                    ]:
                        self.assertEqual(
                            key in plan, mode == "desktop" and distro == "kali", key
                        )
        with self.assertRaises(SystemExit):
            s.select("desktop", None, "flameshot", False, "ubuntu")
        with self.assertRaises(SystemExit):
            s.select("server", ["Kali"], None, False, "kali")
        self.assertEqual(
            s.select("desktop", None, "keepassxc", False, "ubuntu"),
            {"Desktop": ["keepassxc"]},
        )

    def test_obsidian(self):
        with (
            patch.object(s, "run") as run,
            patch.object(s.subprocess, "check_output", return_value="abcdef123456789"),
        ):
            self.assertEqual(s.install_flatpak(s.TOOLS["obsidian"]), "abcdef123456")
            self.assertEqual(run.call_count, 2)
            for call in run.call_args_list:
                self.assertIn("--user", call.args)
            self.assertIn("--or-update", run.call_args.args)
            self.assertIn("app/md.obsidian.Obsidian", run.call_args.args)

    def test_flatpak_commit_verification(self):
        commit = "a" * 64
        app = [*s.TOOLS["obsidian"], commit]
        with (
            patch.object(s, "run") as run,
            patch.object(
                s.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)
            ),
            patch.object(s.subprocess, "check_output", side_effect=[commit, "b" * 64]),
        ):
            self.assertEqual(s.install_flatpak(app), commit[:12])
            self.assertIn("--commit=" + commit, run.call_args.args)
            with self.assertRaisesRegex(SystemExit, "commit mismatch"):
                s.install_flatpak(app)

    def test_cli(self):
        def run(*args):
            return subprocess.check_output([ROOT / "install.sh", *args], text=True)

        self.assertNotIn("i3-wm", run("--dry-run", "--server"))
        self.assertIn("obsidian", run("--dry-run", "--desktop"))
        self.assertEqual(run("--catalog"), s.page())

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
                patch.object(s.desktop, "appearance"),
                patch.object(s.protection, "install", return_value="1.5.32"),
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
                    with self.assertRaises(SystemExit):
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
                    (home / ".config/i3/config").exists(),
                    "--desktop" in argv and distro == "kali",
                )
                return [c.args for c in calls.call_args_list if "dpkg" in c.args]

    def test_kali(self):
        args = ["--server", "--tools", "ruff", "--replace-kali"]
        self.assertEqual(
            self.simulate("kali", args)[-1], ("sudo", "dpkg", "--remove", "ruff")
        )
        self.assertFalse(self.simulate("kali", args[:-1]))
        self.assertFalse(self.simulate("kali", ["--desktop", "--tools", "ruff"]))
        self.simulate("kali", args, True)

    def test_ubuntu(self):
        self.assertFalse(
            self.simulate("ubuntu", ["--desktop", "--tools", "ruff", "--replace-kali"])
        )
