"""Catalog edits for install.sh. No package manager calls."""

import argparse
import json
import re
from pathlib import Path

PATH = Path(__file__).with_name("catalog.json")
METHODS = ("apt", "pypi", "source", "flatpak")


def pin(row):
    return row[6] if len(row) == 7 else None


def validate(catalog):
    seen = set()
    commands = set()
    for section, rows in catalog.items():
        for row in rows:
            if len(row) not in (6, 7) or not all(
                isinstance(x, str) and x.strip() for x in row
            ):
                raise SystemExit(f"Invalid catalog entry in {section}")
            key, _, method, command, _, _ = row[:6]
            if method not in METHODS or not re.fullmatch(
                r"[a-zA-Z0-9][a-zA-Z0-9.+_-]*", key
            ):
                raise SystemExit(f"Invalid package or method for {key}")
            if key in ("Packages", "Settings", "Library") or key in seen:
                raise SystemExit(f"Duplicate package {key}")
            seen.add(key)
            version = pin(row)
            if method == "flatpak":
                if section not in ("Desktop", "Kali"):
                    raise SystemExit("Flatpak apps require Desktop or Kali")
                if key != "obsidian" and not re.fullmatch(
                    r"[a-zA-Z][\w-]*(?:\.[\w-]+){2,}", key
                ):
                    raise SystemExit("Use the full Flathub ID")
                pattern = r"[0-9a-f]{64}"
            elif method == "apt":
                if not re.fullmatch(r"[a-z0-9][a-z0-9.+-]*[a-z0-9+]", key):
                    raise SystemExit(f"Invalid apt package {key}")
                pattern = r"[0-9][a-zA-Z0-9.+:~-]*"
            else:
                if (
                    not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", command)
                    or command in commands
                ):
                    raise SystemExit(f"Invalid or duplicate executable {command}")
                commands.add(command)
                pattern = r"(?:[0-9]+!)?[0-9][a-zA-Z0-9.+_-]*"
            if version and not re.fullmatch(pattern, version):
                raise SystemExit(
                    f"Expected an exact {method} version or full Flatpak commit for {key}"
                )


def spec(row):
    version = pin(row)
    if not version:
        return row[0]
    separator = {"apt": "=", "flatpak": "@"}.get(row[2], "==")
    return row[0] + separator + version


def edit(argv, catalog, tools, page):
    parser = argparse.ArgumentParser(prog="./install.sh " + argv[0])
    parser.add_argument("app")
    if argv[0] == "add":
        parser.add_argument("--method", choices=METHODS, default="apt")
        parser.add_argument("--section", choices=catalog)
        parser.add_argument("--command")
        parser.add_argument("--description")
        parser.add_argument("--example")
        parser.add_argument("--version")
    elif argv[0] == "pin":
        parser.add_argument("version")
    args = parser.parse_args(argv[1:])
    key = args.app
    if argv[0] == "add":
        if key in tools:
            parser.error(
                f"{key} already exists. Use ./install.sh pin to change its version."
            )
        gui = args.method == "flatpak"
        section = args.section or ("Desktop" if gui else "Terminal")
        command = args.command or key
        example = "flatpak run " + key if gui else command + " --help"
        row = [
            key,
            "new",
            args.method,
            command,
            args.description or key,
            args.example or example,
        ]
        if args.version is not None:
            row.append(args.version)
        catalog[section].append(row)
    else:
        if key not in tools:
            parser.error(f"Unknown app {key}")
        row = tools[key]
        row[6:] = [args.version] if argv[0] == "pin" else []
    validate(catalog)
    # Keep one entry per line so adding a tool makes a small diff.
    blocks = []
    for name, rows in catalog.items():
        entries = ",\n".join(
            "    " + json.dumps(r, separators=(",", ":"), ensure_ascii=False)
            for r in rows
        )
        blocks.append(f"  {json.dumps(name)}: [\n{entries}\n  ]")
    picker = page()
    temp = PATH.with_suffix(".tmp")
    temp.write_text("{\n" + ",\n".join(blocks) + "\n}\n")
    temp.replace(PATH)
    (PATH.parent.parent / "comparison.html").write_text(picker)
    desktop = " --desktop" if row in catalog["Desktop"] + catalog["Kali"] else ""
    print(
        f"Saved {spec(row)}. Preview with ./install.sh{desktop} --tools {key} --dry-run"
    )
