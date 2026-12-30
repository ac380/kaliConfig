"""Render three original 3840 × 2160 wallpapers with GdkPixbuf."""

import math
from pathlib import Path

NAMES = ("tide", "dusk", "orbit")


def design(name):
    if name == "tide":
        bg, glow, accent = "080e20", "2552a1", "66f9ed"
    elif name == "dusk":
        bg, glow, accent = "180f2d", "992760", "ffb675"
    else:
        bg, glow, accent = "060e19", "15556c", "a7d6ff"
    body = f"""<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="2160" viewBox="0 0 1920 1080">
    <defs><radialGradient id="sky" cx="65%" cy="43%" r="65%"><stop stop-color="#{glow}"/><stop offset="1" stop-color="#{bg}"/></radialGradient>
    <linearGradient id="sun" x2="0" y2="1"><stop stop-color="#{accent}"/><stop offset="1" stop-color="#{glow}"/></linearGradient></defs>
    <rect width="1920" height="1080" fill="url(#sky)"/>"""
    if name == "orbit":
        for i in range(60):
            body += f'<ellipse cx="1200" cy="555" rx="{235 + i * 14}" ry="{225 + i * 3}" transform="rotate({-40 + i * 0.21} 1200 555)" stroke="#{accent}" stroke-width="1.2" opacity="{0.12 + 0.6 * (i % 9 == 0)}" fill="none"/>'
        body += '<circle cx="1200" cy="555" r="205" fill="url(#sun)"/><circle cx="1162" cy="580" r="200" fill="#071325"/>'
    else:
        if name == "dusk":
            body += '<circle cx="1250" cy="485" r="232" fill="url(#sun)"/>'
        for i in range(110):
            y = 400 + i * 5
            falls = math.sin(i / 23) * 250
            path = f"M-20 {y} C480 {y + falls + 520} 660 {y - falls - 340} 1130 {y + falls} S1710 {y + falls - 355} 1940 {y - 60}"
            body += f'<path d="{path} V1100 H-20 Z" fill="#{bg}" fill-opacity=".09" stroke="#{accent}" stroke-opacity="{0.23 + 0.6 * (i % 15 == 0)}" stroke-width="1.2"/>'
    return body + "</svg>"


def render(folder):
    import gi

    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name in NAMES:
        svg = design(name)
        src = folder / (name + ".svg")
        out = folder / (name + ".png")
        if src.exists() and out.exists() and src.read_text() == svg:
            continue
        src.write_text(svg)
        GdkPixbuf.Pixbuf.new_from_file(str(src)).savev(str(out), "png", [], [])
