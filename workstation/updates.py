"""Remember additive choices locally. Versions and sources always come from Git."""

import json
import os
import subprocess
from pathlib import Path


def read(data):
    path = data / "choices.json"
    if path.exists():
        return json.loads(path.read_text())
    old = data / "versions.json"
    # Upgrade existing installations using only the previously recorded apps.
    return {
        "mode": "desktop"
        if (data / "launcher.json").exists() or (data / "theme-enabled").exists()
        else "server",
        "sections": [],
        "tools": list(json.loads(old.read_text())) if old.exists() else [],
    }


def remember(data, mode, sections, selected):
    choices = read(data)
    if mode == "desktop":
        choices["mode"] = mode
    choices["sections"] = sorted(set(choices["sections"]).union(sections))
    choices["tools"] = sorted(set(choices["tools"]).union(selected))
    tmp = data / "choices.tmp"
    tmp.write_text(json.dumps(choices, indent=2))
    tmp.replace(data / "choices.json")


def selection(data, catalog, distro, server):
    if not any((data / name).exists() for name in ("choices.json", "versions.json")):
        raise SystemExit("No saved installation. Run ./install.sh first.")
    choices = read(data)
    mode = "server" if server else choices["mode"]
    allowed = set(catalog)
    if mode == "server":
        allowed -= {"Desktop", "Kali"}
    if distro != "kali":
        allowed.discard("Kali")
    keys = [
        row[0]
        for group, rows in catalog.items()
        if group in allowed
        for row in rows
        if group in choices["sections"] or row[0] in choices["tools"]
    ]
    return mode, ",".join(keys)


def refresh(root, args):
    if os.geteuid() == 0:
        raise SystemExit("Run update as your regular user.")

    def git(*cmd):
        return subprocess.check_output(
            ["git", "-C", str(root), *cmd], text=True
        ).strip()

    if git("status", "--porcelain"):
        raise SystemExit(
            "Uncommitted changes. Commit them first or use ./install.sh update --local."
        )
    if not git("branch", "--show-current"):
        raise SystemExit("Check out a tracking branch first or use update --local.")
    git("rev-parse", "--verify", "@{upstream}")
    subprocess.run(["git", "-C", str(root), "pull", "--ff-only"], check=True)
    installer = Path(root) / "install.sh"
    os.execv(installer, [str(installer), *args, "--local"])
