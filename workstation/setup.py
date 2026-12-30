"""kaliConfig v2 workstation installer."""

import argparse
import json
import os
import platform
import shlex
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import catalog
import display
import homepage
import github_apps
import protection
import gnome_menu
import jobs
import updates
import desktop
import wallpapers
from display import banner, tint

HERE = Path(__file__).resolve().parent
HOME = Path.home()
DATA = HOME / ".local/share/kaliconfig"
BIN = HOME / ".local/bin"
BASE = "ca-certificates python3-venv python3-pip git tmux zsh curl unzip".split()
KALI_GUI = "i3-wm i3blocks i3status rofi xfce4-terminal thunar dunst x11-xserver-utils fonts-dejavu-core".split()
OBSIDIAN = "md.obsidian.Obsidian"
CATALOG = catalog.load()
TOOLS = {app[0]: app for apps in CATALOG.values() for app in apps}
TIME = "mcp-server-time"


def virtualization():
    if shutil.which("systemd-detect-virt"):
        return (
            subprocess.run(
                ["systemd-detect-virt"], capture_output=True, text=True
            ).stdout.strip()
            or "unknown"
        )
    return "unknown"


def wsl(env):
    return bool(
        env.get("WSL_DISTRO_NAME")
        or env.get("WSL_INTEROP")
        or "microsoft" in platform.release().lower()
    )


def detect(env, manager):
    if env.get("SSH_CONNECTION") or env.get("SSH_TTY") or wsl(env):
        return "server"
    if manager or env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"):
        return "desktop"
    return "server"


def run(*cmd, cwd=None, env=None):
    with (DATA / "install.log").open("a") as log:
        print(shlex.join(map(str, cmd)), file=log, flush=True)
        subprocess.run(
            cmd, cwd=cwd, env=env, check=True, stdout=log, stderr=subprocess.STDOUT
        )


def install_app(app):
    package, _, method, command, _, _ = app[:6]
    directory = DATA / "envs" / package
    python = directory / "bin/python"
    link = BIN / command
    target = directory / "bin" / command
    if os.path.lexists(link) and not (link.is_symlink() and link.readlink() == target):
        raise SystemExit(
            f"Existing command preserved at {link}. Resolve the conflict and retry."
        )
    if not python.exists():
        run(sys.executable, "-m", "venv", directory)
    flags = ["--no-binary", package] if method == "source" else []
    protection.pip_install(
        run,
        BIN,
        python,
        "--quiet",
        "--upgrade",
        *flags,
        catalog.spec(app),
    )
    run(python, "-m", "pip", "check")
    if not os.access(target, os.X_OK):
        raise SystemExit(f"Missing executable {target}")
    run(target, "--help")
    if not link.is_symlink():
        link.symlink_to(target)
    return subprocess.check_output(
        [
            python,
            "-c",
            "import importlib.metadata as m,sys; print(m.version(sys.argv[1]))",
            package,
        ],
        text=True,
    ).strip()


def create(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x") as f:
            f.write(content)
    except FileExistsError:
        print(f"  Keeping {path}")


def install_flatpak(row):
    app = OBSIDIAN if row[0] == "obsidian" else row[0]
    commit = catalog.pin(row)
    run(
        "flatpak",
        "remote-add",
        "--user",
        "--if-not-exists",
        "flathub",
        "https://flathub.org/repo/flathub.flatpakrepo",
    )
    flags = ["--user", "--noninteractive"]
    if commit:
        if subprocess.run(
            ["flatpak", "info", "--user", app], capture_output=True
        ).returncode:
            run("flatpak", "install", *flags, "flathub", "app/" + app)
        run("flatpak", "update", *flags, "--commit=" + commit, "app/" + app)
    else:
        run("flatpak", "install", *flags, "--or-update", "flathub", "app/" + app)
    actual = subprocess.check_output(
        ["flatpak", "info", "--user", "--show-commit", app], text=True
    ).strip()
    if commit and actual != commit:
        raise SystemExit(f"Flatpak commit mismatch for {app}")
    return actual[:12]


def configure(mode, mcp, distro):
    (DATA / "shell").write_text((HERE / "shell").read_text())
    line = '. "$HOME/.local/share/kaliconfig/shell"'
    for name in (".bashrc", ".zshrc"):
        path = HOME / name
        if path.is_symlink():
            print(f"  Skipping symlink {path}")
            continue
        if not path.exists() or line not in path.read_text().splitlines():
            with path.open("a") as f:
                f.write(f"\n{line}\n")
    create(HOME / ".tmux.conf", (HERE / "tmux.conf").read_text())
    if mode == "desktop":
        if distro == "kali":
            create(HOME / ".config/i3/config", (HERE / "i3").read_text())
        create(
            HOME / ".local/share/applications/kaliconfig.desktop",
            "[Desktop Entry]\nType=Application\nName=kaliConfig Library\n"
            f"Exec=xdg-open {(DATA / 'index.html').as_uri()}\nIcon=utilities-terminal\n",
        )
    if mcp:
        config = {"mcpServers": {"time": {"command": str(BIN / TIME), "args": []}}}
        (DATA / "mcp.json").write_text(json.dumps(config, indent=2) + "\n")


def page(versions=None, profile="Compare & select"):
    data = {"catalog": CATALOG, "versions": versions, "profile": profile}
    return (
        (HERE / "index.html")
        .read_text()
        .replace("@DATA@", json.dumps(data).replace("<", "\\u003c"))
    )


def publish(profile, versions, bookmarks=None):
    if bookmarks is None:
        bookmarks = homepage.load()
    (DATA / "index.html").write_text(
        homepage.render(bookmarks, page(versions, profile), profile)
    )
    lines = []
    for section, apps in CATALOG.items():
        rows = [
            f"  {command:18} {desc}  ·  {example}"
            for key, _, _, command, desc, example, *_ in apps
            if key in versions
        ]
        if rows:
            lines.extend(["\n" + section, *rows])
    if profile.endswith("/ desktop"):
        groups = {
            name: [row for row in apps if row[0] in versions]
            for name, apps in CATALOG.items()
        }
        desktop.shortcuts(HOME, DATA)
        if gnome_menu.supported():
            gnome_menu.generate(
                HOME, DATA, {name: rows for name, rows in groups.items() if rows}
            )
            gnome_menu.extension(gnome_menu.STOCK, True)
    if (DATA / "theme-enabled").exists():
        (HOME / "Pictures/kaliConfig").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(DATA / "index.html", HOME / "Pictures/kaliConfig/index.html")
    (DATA / "menu.txt").write_text("\n".join(lines) + "\n")
    state = DATA / "versions.tmp"
    state.write_text(json.dumps(versions, indent=2))
    state.replace(DATA / "versions.json")


def apt_version(package):
    result = subprocess.run(
        ["dpkg-query", "-W", "-f=${db:Status-Status} ${Version}", package],
        capture_output=True,
        text=True,
    )
    return result.stdout.split()[-1] if result.stdout.startswith("installed ") else None


def duplicates(selected):
    # Only standalone packages with the same executable. Never remove dependencies.
    return [
        key
        for key in ("ruff", "pipdeptree", "rich-cli", "tldr")
        if key in selected and apt_version(key)
    ]


def defaults(mode, distro):
    sections = ["Terminal", "Development", "Data"]
    if mode == "desktop":
        sections.append("Desktop")
        if distro == "kali":
            sections.append("Kali")
    return sections


def select(mode, sections, tools, mcp, distro):
    if tools is not None:
        selected = set(tools.split(",")) if tools else set()
    else:
        selected = {
            app[0]
            for name in sections or defaults(mode, distro)
            for app in CATALOG[name]
        }
    if mcp:
        selected.add(TIME)
    unknown = selected - TOOLS.keys()
    if unknown:
        raise SystemExit("Unknown tools: " + ", ".join(sorted(unknown)))
    kali_apps = {a[0] for a in CATALOG["Kali"]}
    if distro != "kali" and selected & kali_apps:
        raise SystemExit("The Kali desktop section requires Kali Linux.")
    if mode == "server" and selected & (kali_apps | {a[0] for a in CATALOG["Desktop"]}):
        raise SystemExit("Desktop apps require --desktop.")
    return {
        name: [a[0] for a in apps if a[0] in selected]
        for name, apps in CATALOG.items()
        if any(a[0] in selected for a in apps)
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        nargs="?",
        choices=["update"],
        help="Fast-forward the checkout and update saved selections",
    )
    parser.add_argument(
        "--local",
        action="store_true",
        help="Use update with the current checkout without pulling",
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--server", "--headless", dest="mode", action="store_const", const="server"
    )
    modes.add_argument("--desktop", dest="mode", action="store_const", const="desktop")
    picks = parser.add_mutually_exclusive_group()
    picks.add_argument("--section", action="append", choices=CATALOG)
    picks.add_argument("--tools", help="Comma-separated catalog IDs")
    previews = parser.add_mutually_exclusive_group()
    previews.add_argument(
        "--homepage", action="store_true", help="Write the offline start page to stdout"
    )
    previews.add_argument(
        "--catalog", action="store_true", help="Write the HTML picker to stdout"
    )
    parser.add_argument(
        "--mcp", action="store_true", help="Include the time MCP server"
    )
    parser.add_argument(
        "--replace-kali",
        action="store_true",
        help="Remove matching Kali packages after verification",
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("-y", "--yes", action="store_true")
    controls = parser.add_mutually_exclusive_group()
    controls.add_argument(
        "--background", action="store_true", help="Start in a detached tmux session"
    )
    controls.add_argument(
        "--foreground", action="store_true", help="Stay in this terminal without tmux"
    )
    controls.add_argument(
        "--attach", action="store_true", help="Reconnect to the live installer"
    )
    controls.add_argument(
        "--status", action="store_true", help="Show active work or the last summary"
    )
    parser.add_argument(
        "--jobs",
        type=int,
        choices=range(1, 9),
        default=3,
        help="Concurrent independent apps (default 3)",
    )
    controls.add_argument(
        "--restore-appearance",
        action="store_true",
        help="Restore saved theme and Firefox preferences",
    )
    controls.add_argument(
        "--look",
        choices=wallpapers.NAMES,
        help="Apply a desktop look after installation",
    )
    parser.add_argument(
        "--no-theme",
        action="store_true",
        help="Keep current appearance and Firefox homepage",
    )
    args = parser.parse_args()
    if args.local and not args.action:
        parser.error("--local requires update")
    if args.action:
        if (
            args.section
            or args.tools is not None
            or args.mcp
            or args.replace_kali
            or args.homepage
            or args.catalog
            or args.attach
            or args.status
            or args.restore_appearance
            or args.look
            or args.mode == "desktop"
        ):
            parser.error(
                "update uses saved selections. Run ./install.sh separately to change them."
            )
        if (
            not (DATA / "choices.json").exists()
            and not (DATA / "versions.json").exists()
        ):
            parser.error("No saved installation. Run ./install.sh first.")
        if not args.local and not args.dry_run:
            if jobs.active():
                raise SystemExit(
                    "Installation already running. Use ./install.sh --attach."
                )
            updates.refresh(HERE.parent, sys.argv[1:])
    if args.restore_appearance or args.look:
        if args.dry_run:
            parser.error("Appearance commands cannot be combined with --dry-run")
        if args.look and wsl(os.environ):
            parser.error("Desktop appearance requires a native graphical session.")
        desktop.appearance(HOME, DATA, args.look or "restore")
        return
    if args.status or args.attach:
        raise SystemExit(jobs.attach(DATA) if args.attach else jobs.status(DATA))
    if args.catalog:
        print(page(), end="")
        return
    bookmarks = homepage.load()
    if args.homepage:
        print(
            homepage.render(bookmarks, page(), "Preview · Browse the full catalog"),
            end="",
        )
        return
    distro = platform.freedesktop_os_release()["ID"]
    if args.action:
        args.mode, args.tools = updates.selection(
            DATA, CATALOG, distro, args.mode == "server" or wsl(os.environ)
        )
        args.no_theme = args.no_theme or not (DATA / "theme-enabled").exists()
    mode = args.mode or detect(
        os.environ, Path("/etc/X11/default-display-manager").exists()
    )
    on_wsl = wsl(os.environ)
    if on_wsl and args.mode == "desktop":
        raise SystemExit("WSL uses the terminal profile. Run with --server.")
    info = f"{distro}  ·  {github_apps.architecture()}  ·  {'WSL' if on_wsl else virtualization()}"
    interactive = sys.stdin.isatty() and not (args.yes or args.dry_run)
    banner(f"{info}  ·  {mode}")
    visual = interactive and display.rich() and args.tools is None and not args.section
    if visual:
        mode, args.section = display.choose(
            info,
            mode,
            not args.mode and not on_wsl,
            CATALOG,
            defaults,
            distro,
            args.mcp,
        )
        args.mcp = False  # The picker has folded this flag into the selected sections.
    elif interactive and not args.mode and not on_wsl:
        choice = input(f"  [1] Server    [2] Desktop    Enter keeps {mode} › ").strip()
        if choice not in ("", "1", "2"):
            raise SystemExit("Cancelled")
        mode = {"1": "server", "2": "desktop"}.get(choice, mode)
    if interactive and args.tools is None and not args.section:
        standard = defaults(mode, distro)
        options = {str(i): name for i, name in enumerate([*standard, "MCP"], 1)}
        for i, name in options.items():
            print(tint(f"  {i}  {name:14}") + " ".join(a[3] for a in CATALOG[name]))
        numbers = " ".join(i for i, name in options.items() if name in standard)
        choice = input(f"  Sections [{numbers}] › ").replace(",", " ").split()
        if choice:
            if not all(i in options for i in choice):
                raise SystemExit("Invalid section")
            args.section = [options[i] for i in choice]
    groups = select(mode, args.section, args.tools, args.mcp, distro)
    # Safe Chain is a prerequisite even for a single tool or an older saved profile.
    if protection.KEY not in TOOLS:
        raise SystemExit(
            "Required safe-chain entry missing from workstation/catalog.json"
        )
    protection.check(TOOLS[protection.KEY])
    groups = {
        name: [k for k in keys if k != protection.KEY] for name, keys in groups.items()
    }
    groups = {name: keys for name, keys in groups.items() if keys}
    selected = [key for items in groups.values() for key in items]
    packages = BASE.copy()
    if any(
        TOOLS[k][2] == github_apps.SOURCE and TOOLS[k][7]["build"] == "go"
        for k in selected
    ):
        packages.append("golang-go")
    if mode == "desktop":
        packages.extend(["xdg-utils", *desktop.PACKAGES])
        if gnome_menu.supported():
            print("  GNOME Apps Menu · log out and back in after installing")
        if distro == "kali":
            packages.extend(KALI_GUI)
    if any(TOOLS[k][2] == "flatpak" for k in selected):
        packages.extend(["flatpak", "xdg-desktop-portal-gtk"])
    prerequisites = set(packages)
    packages = list(
        dict.fromkeys(packages + [k for k in selected if TOOLS[k][2] == "apt"])
    )
    packages = [
        catalog.spec(TOOLS[k]) if k in selected and TOOLS[k][2] == "apt" else k
        for k in packages
    ]
    print(tint(f"\n  {mode}  ·  Bash / Zsh / tmux / library"))
    print(
        "  Protection  "
        + catalog.spec(TOOLS[protection.KEY])
        + " · shell setup and installer pip"
    )
    print("  apt     " + " ".join(packages))
    for method in ("source", "pypi", "flatpak", *github_apps.FIELDS):
        names = [catalog.spec(TOOLS[k]) for k in selected if TOOLS[k][2] == method]
        if names:
            print(f"  {method:8} " + " ".join(names))
    if mode == "desktop" and not args.no_theme:
        print("  Desktop theme, wallpaper and Firefox homepage (--no-theme to skip)")
    cleanup = duplicates(selected) if distro == "kali" and not args.action else []
    if cleanup:
        print("  Matching system packages: " + ", ".join(cleanup))
        if interactive and not args.replace_kali:
            args.replace_kali = (
                input(
                    "  Remove these system-wide after verifying local copies? [y/N] "
                ).lower()
                == "y"
            )
        print(
            "  "
            + (
                "Remove after verification"
                if args.replace_kali
                else "Keep system copies"
            )
        )
    if args.dry_run:
        return
    if distro not in ("kali", "ubuntu", "debian") or sys.version_info < (3, 10):
        raise SystemExit("Requires Kali, Ubuntu or Debian with Python 3.10+")
    if os.geteuid() == 0:
        raise SystemExit("Run as your regular user. Only system packages require sudo.")
    if not args.yes and (
        not interactive or input("\n  Install this plan? [y/N] ").lower() != "y"
    ):
        raise SystemExit("Cancelled")
    if args.background or (interactive and not args.foreground):
        flags = [
            "--foreground",
            "--yes",
            "--" + mode,
            "--jobs",
            str(args.jobs),
        ]
        if args.tools is not None:
            flags.extend(["--tools", ",".join(selected)])
        else:
            for section in args.section or defaults(mode, distro):
                flags.extend(["--section", section])
            if args.mcp:
                flags.append("--mcp")
        if args.no_theme:
            flags.append("--no-theme")
        if args.replace_kali:
            flags.append("--replace-kali")
        jobs.launch(flags)
        if args.background:
            return
        raise SystemExit(jobs.attach(DATA))
    DATA.mkdir(parents=True, exist_ok=True)
    BIN.mkdir(parents=True, exist_ok=True)
    state = DATA / "versions.json"
    versions = json.loads(state.read_text()) if state.exists() else {}
    tasks = {
        "System": ["Packages", protection.KEY],
        **groups,
        "Workspace": ["Settings", "Library"],
    }
    if mode == "desktop" and not args.no_theme:
        tasks["Workspace"].append("Appearance")
    if cleanup and args.replace_kali:
        tasks["Cleanup"] = ["Remove duplicates"]
    profile = f"{distro} / {mode}"
    flatpak_lock = threading.Lock()
    progress = jobs.Progress(DATA, f"{info}  ·  {mode}", tasks)
    apt_errors = {}

    def worker(key):
        if key == "Packages":
            run("sudo", "apt-get", "update")
            if mode == "desktop" and gnome_menu.supported():
                split = "gnome-shell-extension-apps-menu"
                available = subprocess.run(
                    ["apt-cache", "show", split], capture_output=True
                )
                packages.append(
                    split
                    if available.returncode == 0 and available.stdout
                    else "gnome-shell-extensions"
                )
            install = (
                "sudo",
                "apt-get",
                "install",
                "-y",
                "--no-remove",
                "--no-install-recommends",
            )
            try:
                run(*install, *packages)
            except subprocess.CalledProcessError:
                # A missing optional package must not block the rest of the catalog.
                base = [p for p in packages if p.split("=")[0] in prerequisites]
                run(*install, *base)
                for package in packages:
                    if package not in base:
                        try:
                            run(*install, package)
                        except subprocess.CalledProcessError as exc:
                            apt_errors[package.split("=")[0]] = exc
        elif key == protection.KEY:
            versions[key] = protection.install(
                TOOLS[key], DATA, BIN, run, github_apps.release
            )
        elif key == "Settings":
            configure(mode, TIME in progress.state["done"], distro)
        elif key == "Library":
            sections = (
                [] if args.tools is not None else args.section or defaults(mode, distro)
            )
            updates.remember(DATA, mode, sections, selected)
            publish(profile, versions, bookmarks)
        elif key == "Appearance":
            marker = DATA / "theme-enabled"
            name = Path(marker.read_text()).stem if marker.exists() else "tide"
            desktop.appearance(HOME, DATA, name)
        elif key == "Remove duplicates":
            run("sudo", "-n", "-v")
            run("sudo", "dpkg", "--no-act", "--remove", *cleanup)
            run("sudo", "dpkg", "--remove", *cleanup)
        elif TOOLS[key][2] in github_apps.FIELDS:
            versions[key] = github_apps.install(TOOLS[key], DATA, BIN, run)
        elif TOOLS[key][2] == "flatpak":
            with flatpak_lock:
                versions[key] = install_flatpak(TOOLS[key])
        elif TOOLS[key][2] == "apt":
            if key in apt_errors:
                raise apt_errors[key]
            actual = apt_version(key)
            if not actual or catalog.pin(TOOLS[key]) not in (None, actual):
                raise SystemExit(f"Could not verify {key}")
            versions[key] = actual
        else:
            versions[key] = install_app(TOOLS[key])

    if not progress.execute(
        worker, selected, args.jobs, lambda: subprocess.run(["sudo", "-v"], check=True)
    ):
        raise SystemExit(1)
    print(f"  Open a new shell. Library: {DATA / 'index.html'}")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        sys.exit(
            f"Failed ({e.returncode}): {shlex.join(map(str, e.cmd))}. See {DATA / 'install.log'}"
        )
    except (OSError, EOFError, KeyboardInterrupt) as e:
        sys.exit(f"Setup stopped. {e}")
