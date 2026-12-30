import json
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
        self.path = self.root / "workstation/catalog.json"
        self.catalog = json.loads(self.path.read_text())

    def cli(self, *args):
        return subprocess.check_output(
            [self.root / "install.sh", *args], text=True, stderr=subprocess.STDOUT
        )

    def save(self):
        self.path.write_text(json.dumps(self.catalog))

    def test_repo_pins(self):
        app = {"package": "black", "method": "pypi", "version": "24.10.0"}
        self.catalog["Development"].append(app)
        self.catalog["Terminal"].append(
            {"package": "tree", "method": "apt", "version": "1:2.1-1"}
        )
        self.catalog["Terminal"].append(
            {"package": "isort", "method": "source", "version": "5.13.2"}
        )
        self.save()
        plan = self.cli("--server", "--dry-run")
        for spec in ("black==24.10.0", "tree=1:2.1-1", "isort==5.13.2"):
            self.assertIn(spec, plan)
        self.assertIn("24.10.0", self.cli("--catalog"))
        app["version"] = "25.1.0"
        self.save()
        self.assertIn("black==25.1.0", self.cli("--dry-run", "--tools", "black"))
        del app["version"]
        self.save()
        self.assertNotIn("black==", self.cli("--dry-run", "--tools", "black"))

    def test_read_only(self):
        before = self.path.read_bytes()
        for args in [("add", "tree"), ("pin", "ruff", "1.0"), ("unpin", "ruff")]:
            with self.assertRaises(subprocess.CalledProcessError):
                self.cli(*args)
        self.cli("--dry-run")
        self.cli("--catalog")
        self.assertEqual(before, self.path.read_bytes())
        self.assertFalse((self.root / "comparison.html").exists())

    def test_invalid_entries(self):
        app = {"package": "black", "method": "pypi"}
        for change in (
            {"version": ">=1"},
            {"version": 1},
            {"verison": "1"},
            {"package": "ruff"},
            {"command": "../bin"},
            {"method": "unknown"},
        ):
            self.catalog["Data"] = [app | change]
            self.save()
            with self.assertRaises(subprocess.CalledProcessError):
                self.cli("--dry-run")

    def test_flatpak(self):
        key = "org.gnome.Calculator"
        self.catalog["Desktop"].append(
            {"package": key, "method": "flatpak", "version": "a" * 64}
        )
        self.save()
        self.assertIn(key + "@" + "a" * 64, self.cli("--desktop", "--dry-run"))
        self.assertNotIn(key, self.cli("--server", "--dry-run"))
