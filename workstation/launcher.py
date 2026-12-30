"""Native GTK launcher. Reads only the last published installation inventory."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk  # noqa: E402

ROOT = Path(__file__).resolve().parent
os.environ["PATH"] = str(Path.home() / ".local/bin") + ":" + os.environ["PATH"]
STYLE = b"""
window, list {background: #101523; color: #e6ecff;}
button, entry {background: #192136; color: #e6ecff; border: 1px solid #303d5b; border-radius: 8px; padding: 8px;}
button:hover, button:checked {background:#33587a; border-color:#81e7ed;}
row {padding: 9px; border-bottom: 1px solid #283249;}
.title {font-size: 24px; font-weight: bold; color: #8fe6fb;}
.dim {color:#b4bfd8;}
"""


def start(section, row):
    key, _, method, command, _, example = row[:6]
    if key == "fonts-firacode":
        argv = ["xterm", "-hold", "-e", "fc-match", "Fira Code"]
    elif method == "flatpak":
        argv = ["flatpak", "run", "md.obsidian.Obsidian" if key == "obsidian" else key]
    elif section in ("Desktop", "Kali") and key != "fastfetch":
        argv = [command]
    else:
        # Never pass the catalog's example text to a shell.
        argv = [
            "xterm",
            "-hold",
            "-bg",
            "#101523",
            "-fg",
            "#91e7ff",
            "-T",
            example,
            "-e",
            command,
        ]
        if key == "fastfetch":
            if (ROOT / "theme-enabled").exists():
                argv.extend(["--file", str(ROOT / "logo.txt")])
        else:
            argv.append("--help")
    if not shutil.which(argv[0]):
        raise FileNotFoundError(argv[0])
    subprocess.Popen(argv, start_new_session=True)


def window(section="All"):
    groups = json.loads((ROOT / "launcher.json").read_text())
    win = Gtk.Window(title="kaliConfig · Applications")
    win.set_default_size(850, 560)
    win.set_icon_from_file(str(ROOT / "icon.svg"))
    win.connect("destroy", Gtk.main_quit)
    css = Gtk.CssProvider()
    css.load_from_data(STYLE)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 600)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin=22)
    win.add(box)
    title = Gtk.Label(label="╱╱  kaliConfig    Applications", xalign=0)
    title.get_style_context().add_class("title")
    box.pack_start(title, False, False, 0)
    search = Gtk.SearchEntry(placeholder_text="Search by name, command or task")
    box.pack_start(search, False, False, 0)
    tabs = Gtk.Box(spacing=5)
    box.pack_start(tabs, False, False, 0)
    scroll = Gtk.ScrolledWindow()
    box.pack_start(scroll, True, True, 0)
    listing = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
    scroll.add(listing)
    active = section if section in groups else "All"
    buttons = {}

    def launch(_, name, row):
        try:
            start(name, row)
        except OSError as exc:
            dialog = Gtk.MessageDialog(
                transient_for=win, buttons=Gtk.ButtonsType.CLOSE, text=str(exc)
            )
            dialog.run()
            dialog.destroy()

    def refresh(*_):
        for item in listing.get_children():
            listing.remove(item)
        query = search.get_text().casefold()
        for name, rows in groups.items():
            if active not in ("All", name):
                continue
            for row in rows:
                if query not in " ".join(row[:6]).casefold():
                    continue
                line = Gtk.Box(spacing=10)
                text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                text.add(Gtk.Label(label=f"{row[0]}   /   {name}", xalign=0))
                desc = Gtk.Label(
                    label=row[4] + "    ·    " + row[5],
                    xalign=0,
                    wrap=True,
                    selectable=True,
                )
                desc.get_style_context().add_class("dim")
                text.add(desc)
                line.pack_start(text, True, True, 0)
                button = Gtk.Button(
                    label="Open" if name in ("Desktop", "Kali") else "Help"
                )
                button.connect("clicked", launch, name, row)
                line.add(button)
                listing.add(line)
        if not listing.get_children():
            listing.add(Gtk.Label(label="No matching apps"))
        listing.show_all()

    def choose(_, name):
        nonlocal active
        active = name
        for key, b in buttons.items():
            with b.handler_block(b.handler_id):
                b.set_active(key == name)
        refresh()

    for name in ["All", *groups]:
        button = Gtk.ToggleButton(label=name)
        button.set_active(active == name)
        button.handler_id = button.connect("clicked", choose, name)
        tabs.add(button)
        buttons[name] = button
    search.connect("search-changed", refresh)
    refresh()
    win.show_all()
    search.grab_focus()
    return win


if __name__ == "__main__":
    window(sys.argv[1] if len(sys.argv) > 1 else "All")
    Gtk.main()
