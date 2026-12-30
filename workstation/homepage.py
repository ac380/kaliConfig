"""Build the offline start page from the repository's bookmark categories."""

import base64
import html
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = value
    return result


def load(path=HERE / "bookmarks.json"):
    try:
        groups = json.loads(path.read_text(), object_pairs_hook=unique)
        if not isinstance(groups, dict):
            raise ValueError("expected an object mapping category names to lists")
        for category, links in groups.items():
            if not category.strip() or not isinstance(links, list):
                raise ValueError(f"expected a named category and list at {category!r}")
            for i, link in enumerate(links, 1):
                where = f"{category} entry {i}"
                if (
                    not isinstance(link, dict)
                    or not {"name", "url"} <= link.keys()
                    or link.keys() - {"name", "url", "description"}
                    or not all(isinstance(s, str) and s.strip() for s in link.values())
                ):
                    raise ValueError(
                        f"{where} needs name, url and optionally description"
                    )
                url = link["url"]
                parts = urlsplit(url)
                if (
                    parts.scheme not in ("https", "http")
                    or not parts.hostname
                    or parts.username is not None
                    or re.search(r"[\s\\\x00-\x1f]", url)
                ):
                    raise ValueError(
                        f"{where} needs an HTTP(S) URL without credentials"
                    )
                _ = parts.port  # Check malformed or out-of-range ports.
        return list(groups.items())
    except (ValueError, OSError) as exc:
        raise SystemExit(f"{path}: {exc}") from exc


def render(groups, picker, profile):
    files = ("menu/LICENSE", "menu/NOTICE", "OFL-1.1.txt")
    values = {
        "LICENSES": "\n".join((HERE / name).read_text() for name in files),
        "ICON": (HERE / "icon.svg").read_text(),
        "BOOKMARKS": json.dumps(groups).replace("<", "\\u003c"),
        "PROFILE": json.dumps(profile).replace("<", "\\u003c"),
        "PICKER": html.escape(picker, quote=True),
    }
    for i, font in enumerate(("inter-tight", "inter", "plex-mono")):
        values[f"FONT{i}"] = base64.b64encode(
            (HERE / (font + ".woff2")).read_bytes()
        ).decode()
    return re.sub(
        r"@([A-Z0-9]+)@", lambda m: values[m[1]], (HERE / "home.html").read_text()
    )
