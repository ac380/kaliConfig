import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


class CatalogCLI(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[1]
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        shutil.copytree(root / "workstation", self.root / "workstation")
        shutil.copy(root / "install.sh", self.root)

    def cli(self, *args):
        return subprocess.check_output(
            [self.root / "install.sh", *args], text=True, stderr=subprocess.STDOUT
        )

    def test_roundtrip(self):
        self.cli("add", "black", "--method", "pypi", "--version", "24.10.0")
        self.cli("pin", "jq", "1:1.7-2+deb12u1")
        self.cli("pin", "tldr", "3.4.4")
        plan = self.cli("--server", "--dry-run")
        for spec in ("black==24.10.0", "jq=1:1.7-2+deb12u1", "tldr==3.4.4"):
            self.assertIn(spec, plan)
        self.cli("pin", "black", "25.1.0")
        self.assertIn("black==25.1.0", self.cli("--dry-run", "--tools", "black"))
        self.cli("unpin", "black")
        self.assertNotIn("black==", self.cli("--dry-run", "--tools", "black"))
        self.assertEqual(
            self.cli("--catalog"), (self.root / "comparison.html").read_text()
        )

    def test_invalid_edits_preserve_files(self):
        self.cli("add", "tree")
        files = [self.root / "workstation/catalog.json", self.root / "comparison.html"]
        before = [path.read_bytes() for path in files]
        for args in [
            ("add", "tree"),
            ("pin", "missing", "1"),
            ("pin", "ruff", ">=1"),
            ("add", "../tree"),
            ("pin", "obsidian", "123"),
            ("add", "app", "--method", "pypi", "--command", "../bin"),
        ]:
            with self.assertRaises(subprocess.CalledProcessError):
                self.cli(*args)
        self.assertEqual(before, [path.read_bytes() for path in files])

    def test_flatpak(self):
        key = "org.gnome.Calculator"
        self.cli("add", key, "--method", "flatpak", "--version", "a" * 64)
        self.assertIn(key + "@" + "a" * 64, self.cli("--desktop", "--dry-run"))
        self.assertNotIn(key, self.cli("--server", "--dry-run"))
