import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workstation"))
import setup as s  # noqa: E402


class Protection(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.row = s.TOOLS["safe-chain"]

    def test_release_and_setup(self):
        for cpu, suffix in (("x86_64", "x64"), ("aarch64", "arm64")):
            with patch.object(s.platform, "machine", return_value=cpu):
                self.assertEqual(
                    s.github_apps.asset_template(self.row[7]),
                    "safe-chain-linux-" + suffix,
                )
        run = Mock()
        link = self.bin / "safe-chain"
        for version in ("one", "two"):

            def release(app, candidate, work):
                candidate.write_text(version)
                return version

            self.assertEqual(
                s.protection.install(self.row, self.root, self.bin, run, release),
                version,
            )
            self.assertEqual(link.read_text(), version)
            self.assertEqual(link.resolve(), self.root / "safe-chain/bin/safe-chain")
            self.assertEqual(run.call_args_list[-2].args, (link, "setup"))
            run.assert_called_with(link, "pip", "safe-chain-verify")

    def test_no_pip_fallback(self):
        python = self.root / "env/bin/python"
        python.parent.mkdir(parents=True)
        python.with_name("pip").touch()
        previous = os.environ["PATH"]
        run = Mock(side_effect=subprocess.CalledProcessError(1, "safe-chain"))
        with self.assertRaises(subprocess.CalledProcessError):
            s.protection.pip_install(run, self.bin, python, "demo")
        self.assertEqual(run.call_count, 1)
        self.assertEqual(
            run.call_args.args[:3], (self.bin / "safe-chain", "pip", "install")
        )
        env = run.call_args.kwargs["env"]
        self.assertEqual(env["PATH"].split(os.pathsep)[0], str(python.parent))
        self.assertEqual(env["SAFE_CHAIN_MINIMUM_PACKAGE_AGE_HOURS"], "48")
        self.assertEqual(os.environ["PATH"], previous)

    def test_gate_before_parallel_workers(self):
        tracker = s.jobs.Progress(
            self.root,
            "test",
            {
                "System": ["Packages", "safe-chain"],
                "Terminal": ["demo"],
                "Workspace": [],
            },
        )
        seen = []

        def worker(key):
            seen.append(key)
            if key == "safe-chain":
                raise SystemExit("setup failed")

        self.assertFalse(tracker.execute(worker, ["demo"], 3, lambda: None))
        self.assertEqual(seen, ["Packages", "safe-chain"])

    def test_explicit_and_default_selections(self):
        for args in (
            ["--server"],
            ["--desktop"],
            ["--tools", "jq"],
            ["--tools", "safe-chain"],
        ):
            result = subprocess.check_output(
                [ROOT / "install.sh", "--dry-run", *args], text=True
            )
            self.assertEqual(result.count("AikidoSec/safe-chain"), 1)
            self.assertIn("python3-pip", result)
