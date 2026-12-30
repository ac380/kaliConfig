"""Read and validate the repository app catalog."""

import json
import re
from pathlib import Path

import github_apps

PATH = Path(__file__).with_name("catalog.json")
METHODS = ("apt", "pypi", "source", "flatpak", *github_apps.FIELDS)


FIELDS = {"package", "origin", "method", "command", "description", "example", "version"}
SECTIONS = ("Terminal", "Development", "Data", "Desktop", "Kali", "MCP")


def load():
    try:
        data = json.loads(PATH.read_text())
    except (OSError, json.JSONDecodeError) as error:
        raise SystemExit(f"{PATH.name}: {error}") from None
    if not isinstance(data, dict) or set(data) != set(SECTIONS):
        raise SystemExit(
            f"{PATH.name} must contain these sections: {', '.join(SECTIONS)}"
        )
    catalog = {}
    for section, entries in data.items():
        if not isinstance(entries, list):
            raise SystemExit(f"{section} must be a list of apps")
        rows = catalog[section] = []
        for number, app in enumerate(entries, 1):
            where = f"{PATH.name} / {section} / entry {number}"
            if not isinstance(app, dict) or not {"package", "method"} <= app.keys():
                raise SystemExit(f"{where} requires package and method")
            unknown = (
                app.keys() - FIELDS - github_apps.FIELDS.get(str(app["method"]), set())
            )
            if unknown:
                raise SystemExit(
                    f"{where} has unknown fields: {', '.join(sorted(unknown))}"
                )
            if not all(isinstance(v, str) and v.strip() for v in app.values()):
                raise SystemExit(f"{where} requires nonempty strings")
            package = app["package"]
            method = app["method"]
            command = app.get("command", package)
            origin = app.get("origin", "new")
            if origin not in ("ours", "reference", "both", "new"):
                raise SystemExit(f"{where} has invalid origin")
            example = (
                "flatpak run " + package if method == "flatpak" else command + " --help"
            )
            row = [
                package,
                origin,
                method,
                command,
                app.get("description", package),
                app.get("example", example),
            ]
            if method in github_apps.FIELDS:
                github_apps.validate(app)
                row.extend([app.get("tag") or app.get("commit"), app])
            elif "version" in app:
                row.append(app["version"])
            rows.append(row)
    validate(catalog)
    return catalog


def pin(row):
    return row[6] if len(row) >= 7 else None


def validate(catalog):
    seen = set()
    commands = set()
    for section, rows in catalog.items():
        for row in rows:
            key, _, method, command, _, _ = row[:6]
            if method not in METHODS or not re.fullmatch(
                r"[a-zA-Z0-9][a-zA-Z0-9.+_-]*", key
            ):
                raise SystemExit(f"Invalid package or method for {key}")
            if key in ("Packages", "Settings", "Library", "Appearance") or key in seen:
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
            if (
                method not in github_apps.FIELDS
                and version
                and not re.fullmatch(pattern, version)
            ):
                raise SystemExit(
                    f"Expected an exact {method} version or full Flatpak commit for {key}"
                )


def spec(row):
    version = pin(row)
    if row[2] in github_apps.FIELDS:
        app = row[7]
        ref = version or ("latest" if row[2] == github_apps.RELEASE else "HEAD")
        detail = app["build"] if "build" in app else github_apps.asset_template(app)
        return f"{row[0]} ({app['repo']}@{ref}, {detail})"
    if not version:
        return row[0]
    separator = {"apt": "=", "flatpak": "@"}.get(row[2], "==")
    return row[0] + separator + version
