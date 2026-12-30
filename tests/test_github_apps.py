import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "workstation"))
import catalog  # noqa: E402
import github_apps as gh  # noqa: E402


class GithubApps(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.source = dict(
            package="demo", method=gh.SOURCE, repo="owner/demo", build="go"
        )
        self.release = dict(
            package="demo",
            method=gh.RELEASE,
            repo="owner/demo",
            asset="demo-{version}.zip",
        )

    def row(self, app):
        path = self.root / "catalog.json"
        data = json.loads(catalog.PATH.read_text())
        data["Terminal"].append(app)
        path.write_text(json.dumps(data))
        with patch.object(catalog, "PATH", path):
            return catalog.load()["Terminal"][-1]

    def test_validation(self):
        for app in [
            self.source | {"commit": "abcd"},
            self.source | {"tag": "v2", "commit": "a" * 40},
            self.source | {"target": "../src"},
            self.source | {"repo": "owner/../bad"},
            self.release | {"asset": "{unknown}"},
            self.release | {"commit": "a" * 40},
            self.release | {"version": "1"},
            self.release | {"command": "../bin"},
        ]:
            with self.subTest(app=app), self.assertRaises(SystemExit):
                self.row(app)
        self.assertIn("owner/demo@HEAD", catalog.spec(self.row(self.source)))
        self.assertIn("owner/demo@latest", catalog.spec(self.row(self.release)))

    def test_release(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("sub/demo", "binary")
            z.writestr("../../other", "skip")
        payload = buf.getvalue()
        meta = {
            "tag_name": "v1",
            "assets": [
                {
                    "name": "demo-1.zip",
                    "digest": "sha256:" + hashlib.sha256(payload).hexdigest(),
                }
            ],
        }

        def responses(data):
            return [io.BytesIO(json.dumps(meta).encode()), io.BytesIO(data)]

        row = self.row(self.release)
        with patch.object(gh, "urlopen", side_effect=responses(payload)) as fetch:
            self.assertEqual(
                gh.install(row, self.root, self.bin, lambda *args: None), "v1"
            )
            self.assertTrue(
                fetch.call_args_list[0].args[0].full_url.endswith("/latest")
            )
        link = self.bin / "demo"
        self.assertEqual(link.read_text(), "binary")
        self.assertFalse((self.root / "other").exists())
        old = link.readlink()
        with patch.object(gh, "urlopen", side_effect=responses(b"corrupt")) as fetch:
            with self.assertRaisesRegex(SystemExit, "SHA-256 mismatch"):
                gh.install(
                    self.row(self.release | {"tag": "v1"}),
                    self.root,
                    self.bin,
                    lambda *args: None,
                )
            self.assertTrue(
                fetch.call_args_list[0].args[0].full_url.endswith("/tags/v1")
            )
        self.assertEqual(link.readlink(), old)
        self.assertEqual(link.read_text(), "binary")

    def test_real_git_resolution(self):
        repo = self.root / "repo"

        def run(*cmd, **kwargs):
            if "fetch" in cmd:
                cmd = [
                    repo if str(arg).startswith("https://github.com/") else arg
                    for arg in cmd
                ]
            if cmd[0] == "go":
                cmd[3].write_text(
                    "#!/bin/sh\n# " + (kwargs["cwd"] / "file").read_text()
                )
                cmd[3].chmod(0o755)
                return
            subprocess.run(cmd, check=True, capture_output=True, **kwargs)

        run("git", "init", "-q", repo)
        for version in ("one", "two"):
            (repo / "file").write_text(version)
            run("git", "add", "file", cwd=repo)
            run(
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "-m",
                version,
                cwd=repo,
            )
            if version == "one":
                run("git", "tag", "v1", cwd=repo)
                first = subprocess.check_output(
                    ["git", "rev-parse", "HEAD"], cwd=repo, text=True
                ).strip()
        for opts, want in [
            ({"tag": "v1"}, "one"),
            ({"commit": first}, "one"),
            ({}, "two"),
        ]:
            gh.install(self.row(self.source | opts), self.root, self.bin, run)
            self.assertEqual((self.bin / "demo").read_text(), "#!/bin/sh\n# " + want)
        self.assertEqual(len(list((self.root / "github/demo").iterdir())), 1)
