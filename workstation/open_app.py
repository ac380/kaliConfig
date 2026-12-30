"""Entry point for individual GNOME menu items."""

import json
import os
from pathlib import Path
import sys
import subprocess
import pwd


def command_for(key, entry, root):
    terminal, method, command, _, _ = entry
    if method == "flatpak":
        return ["flatpak", "run", "md.obsidian.Obsidian" if key == "obsidian" else key]
    if key == "fonts-firacode":
        return ["fc-match", "Fira Code"]
    if key == "fastfetch":
        return [command] + (
            ["--file", str(root / "logo.txt")]
            if (root / "theme-enabled").exists()
            else []
        )
    return [command, "--help"] if terminal else [command]


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    os.environ["PATH"] = str(Path.home() / ".local/bin") + ":" + os.environ["PATH"]
    apps = json.loads((root / "apps.json").read_text())
    key = sys.argv[1]
    argv = command_for(key, apps[key], root)
    terminal, _, _, description, example = apps[key]
    if not terminal:
        os.execvp(argv[0], argv)
    os.chdir(Path.home())
    print(
        f"\033[1m{key}\033[0m  {description}\n\033[35m$\033[0m {example}\n", flush=True
    )
    # Examples are display text only. Keep the terminal usable after showing help.
    try:
        subprocess.run(argv, stdin=subprocess.DEVNULL, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(exc, flush=True)
    shell = pwd.getpwuid(os.getuid()).pw_shell or "/bin/bash"
    os.execl(shell, shell)
