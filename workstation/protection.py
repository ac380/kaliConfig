"""Use the verified user-local Safe Chain executable for shell and pip installs."""

import os
from pathlib import Path
import tempfile

KEY = "safe-chain"


def check(row):
    if (
        row[2] != "github-release"
        or row[3] != KEY
        or row[7]["repo"].lower() != "aikidosec/safe-chain"
    ):
        raise SystemExit(
            "Expected the official AikidoSec/safe-chain release for safe-chain"
        )


def install(row, data, bin_dir, run, release):
    # Safe Chain writes absolute paths for its scripts and CA into shell hooks.
    # Preserve the install root across upgrades and only replace the binary.
    link = bin_dir / KEY
    root = data / KEY
    target = root / "bin" / KEY
    if os.path.lexists(link) and not (link.is_symlink() and link.readlink() == target):
        raise SystemExit(
            f"Existing command preserved at {link}. Resolve the conflict and retry."
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        work = Path(tmp)
        candidate = work / KEY
        version = release(row[7], candidate, work)
        run(candidate, "--version")
        candidate.replace(target)
    if not link.is_symlink():
        link.symlink_to(target)
    run(link, "setup")
    run(link, "pip", "safe-chain-verify")
    return version


def pip_install(run, bin_dir, python, *args):
    # Shell functions are unavailable in subprocesses. Put only this worker's
    # virtual environment first so parallel installs never share pip targets.
    venv = python.parent.parent
    if not (python.parent / "pip").is_file():
        raise SystemExit(f"Missing virtual environment pip in {venv}")
    env = dict(
        os.environ,
        PATH=f"{python.parent}{os.pathsep}{os.environ['PATH']}",
        VIRTUAL_ENV=str(venv),
        PIP_REQUIRE_VIRTUALENV="1",
        SAFE_CHAIN_MINIMUM_PACKAGE_AGE_HOURS="48",
    )
    run(bin_dir / KEY, "pip", "install", "--no-cache-dir", *args, env=env)
