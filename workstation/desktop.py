"""Per-user desktop integration. Save the original value before changing a setting."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import wallpapers

HERE = Path(__file__).parent
PACKAGES = "python3-gi gir1.2-gtk-3.0 librsvg2-common papirus-icon-theme xterm feh gsettings-desktop-schemas".split()
LOGO = """  ██   ██   ▄████
  ██  ██   ██
  █████    ██
  ██  ██   ██
  ██   ██   ▀████
"""


def launcher(home, data, groups):
    apps = home / ".local/share/applications"
    apps.mkdir(parents=True, exist_ok=True)
    for name in ("launcher.py", "icon.svg"):
        shutil.copyfile(HERE / name, data / name)
    (data / "launcher.json").write_text(json.dumps(groups))

    def entry(key, name, command):
        path = apps / f"kaliconfig-{key}.desktop"
        if not path.is_symlink() and (
            not path.exists() or "Name=kaliConfig" in path.read_text()
        ):
            path.write_text(
                f"[Desktop Entry]\nType=Application\nName={name}\nExec={command}\nIcon={data}/icon.svg\nCategories=Utility;\n"
            )

    for group in ("All", *groups):
        entry(
            group,
            "kaliConfig · " + ("Applications" if group == "All" else group),
            f'/usr/bin/python3 "{data}/launcher.py" {group}',
        )
    entry(
        "TerminalWindow",
        "kaliConfig · Night Terminal",
        'xterm -fa Monospace -fs 12 -bg "#101523" -fg "#b4eaff" -cr "#dd92ff" -T kaliConfig',
    )
    entry(
        "Homepage",
        "kaliConfig · Firefox Home",
        f"firefox {(data / 'index.html').as_uri()}",
    )


def profiles(home):
    for base in (
        home / ".mozilla/firefox",
        home / "snap/firefox/common/.mozilla/firefox",
        home / ".var/app/org.mozilla.firefox/.mozilla/firefox",
        home / ".config/mozilla/firefox",
    ):
        for prefs in base.glob("*/prefs.js"):
            if not prefs.is_symlink() and prefs.resolve().is_relative_to(
                home.resolve()
            ):
                yield prefs.parent


def firefox(home, page, backup, restore):
    # Store only homepage preferences. Never copy the rest of the profile.
    pattern = re.compile(
        r'^user_pref\("browser\.startup\.(?:homepage|page)",.*?\);$', re.M
    )
    for folder in profiles(home):
        user = folder / "user.js"
        prefs = folder / "prefs.js"
        if user.is_symlink():
            continue
        key = str(folder)
        if restore and key not in backup:
            continue
        text = user.read_text() if user.exists() else ""
        old = prefs.read_text()
        block = f'user_pref("browser.startup.homepage", {json.dumps(page.as_uri())});\nuser_pref("browser.startup.page", 1);'
        if restore:
            if (
                (folder / ".parentlock").exists()
                and shutil.which("pgrep")
                and subprocess.run(
                    ["pgrep", "-u", str(os.getuid()), "-x", "firefox|firefox-esr"],
                    capture_output=True,
                ).returncode
                == 0
            ):
                raise SystemExit("Close Firefox and retry --restore-appearance.")
            saved = backup[key]
            if block in text:
                user.write_text(text.replace("\n" + block + "\n", ""))
            if page.as_uri() in old:
                prefs.write_text(pattern.sub("", old).rstrip() + "\n" + saved + "\n")
        elif block not in text:
            backup.setdefault(key, "\n".join(pattern.findall(old)))
            user.write_text(text + "\n" + block + "\n")


def setting(state, kind, schema, key, value, restore=False):
    if kind == "gnome":
        if not shutil.which("gsettings"):
            return
        get = ["gsettings", "get", schema, key]
        put = ["gsettings", "set", schema, key]
    else:
        if not shutil.which("xfconf-query"):
            return
        get = ["xfconf-query", "-c", schema, "-p", key]
        put = [*get, "-s"]
    read = subprocess.run(get, capture_output=True, text=True)
    if read.returncode:
        return
    name = json.dumps([kind, schema, key])
    current = read.stdout.strip()
    if not restore:
        state.setdefault(name, current)
    subprocess.run([*put, value], check=True, capture_output=True)


def appearance(home, data, name):
    file = data / "appearance.json"
    old = (
        json.loads(file.read_text())
        if file.exists()
        else {"settings": {}, "firefox": {}}
    )
    restore = name == "restore"
    if restore and not file.exists():
        print("No saved appearance.")
        return
    folder = home / "Pictures/kaliConfig"
    page = folder / "index.html"
    if restore:
        firefox(home, page, old["firefox"], True)
        for item, val in old["settings"].items():
            setting(old["settings"], *json.loads(item), val, True)
        (data / "theme-enabled").unlink(missing_ok=True)
        if os.getenv("I3SOCK") and shutil.which("xsetroot"):
            subprocess.run(["xsetroot", "-solid", "#101421"])
        file.unlink()
        return
    if not (data / "launcher.json").exists():
        raise SystemExit("Run a desktop install before choosing an appearance.")
    wallpapers.render(folder)
    image = folder / (name + ".png")
    shutil.copyfile(data / "index.html", page)
    (data / "logo.txt").write_text(LOGO)
    (data / "theme-enabled").write_text(str(image))
    desktop = os.getenv("XDG_CURRENT_DESKTOP", "").lower()

    def apply(kind, schema, key, value):
        setting(old["settings"], kind, schema, key, value)

    try:
        if "gnome" in desktop or "ubuntu" in desktop:
            for schema, key, value in [
                ("interface", "color-scheme", "prefer-dark"),
                ("interface", "gtk-theme", "Adwaita-dark"),
                ("interface", "icon-theme", "Papirus-Dark"),
                ("interface", "monospace-font-name", "Monospace 12"),
                ("wm.preferences", "button-layout", "appmenu:minimize,maximize,close"),
                ("wm.preferences", "titlebar-font", "Sans Bold 11"),
                ("background", "picture-uri", image.as_uri()),
                ("background", "picture-uri-dark", image.as_uri()),
                ("background", "picture-options", "zoom"),
            ]:
                apply("gnome", "org.gnome.desktop." + schema, key, value)
            apply(
                "gnome",
                "org.gnome.shell.extensions.dash-to-dock",
                "dash-max-icon-size",
                "40",
            )
            if shutil.which("gsettings"):
                profile = (
                    subprocess.run(
                        [
                            "gsettings",
                            "get",
                            "org.gnome.Terminal.ProfilesList",
                            "default",
                        ],
                        text=True,
                        capture_output=True,
                    )
                    .stdout.strip()
                    .strip("'")
                )
                if re.fullmatch(r"[a-fA-F0-9-]{36}", profile):
                    schema = f"org.gnome.Terminal.Legacy.Profile:/org/gnome/terminal/legacy/profiles:/:{profile}/"
                    for key, value in [
                        ("use-theme-colors", "false"),
                        ("background-color", "#101523"),
                        ("foreground-color", "#b4eaff"),
                    ]:
                        apply("gnome", schema, key, value)
        if "xfce" in desktop and shutil.which("xfconf-query"):
            apply("xfce", "xsettings", "/Net/ThemeName", "Adwaita-dark")
            apply("xfce", "xsettings", "/Net/IconThemeName", "Papirus-Dark")
            apply("xfce", "xfwm4", "/general/theme", "Default-hdpi")
            keys = subprocess.check_output(
                ["xfconf-query", "-c", "xfce4-desktop", "-l"], text=True
            )
            for key in keys.splitlines():
                if key.endswith("/last-image"):
                    apply("xfce", "xfce4-desktop", key, str(image))
        if os.getenv("I3SOCK") and shutil.which("feh"):
            subprocess.run(["feh", "--no-fehbg", "--bg-fill", image], check=True)
        firefox(home, page, old["firefox"], False)
    finally:
        tmp = file.with_suffix(".tmp")
        tmp.write_text(json.dumps(old, indent=2))
        tmp.chmod(0o600)
        tmp.replace(file)
