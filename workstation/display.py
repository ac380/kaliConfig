"""Small terminal dashboard. Plain output for logs and narrow windows."""

# Adapted from haccer/hacking-lab setup.sh (Copyright 2026 Cody Zacharias).
# Apache-2.0, see menu/LICENSE and menu/NOTICE. Changed prompts and task model.
import re
import select
import termios
import tty
import math
import os
import shutil
import sys
import time

COLOR = (
    sys.stdout.isatty() and "NO_COLOR" not in os.environ and os.getenv("TERM") != "dumb"
)
LOGO = [
    "█ █ ▄▀█ █   █   █▀▀ █▀█ █▄ █ █▀▀ █ █▀▀",
    "█▀▄ █▀█ █▄▄ █   █▄▄ █▄█ █ ▀█ █▀  █ █▄█",
]


TRUE = (
    os.environ.get("COLORTERM") in ("truecolor", "24bit") or "VTE_VERSION" in os.environ
)
STOPS = [
    (38, 139, 255),
    (124, 84, 255),
    (226, 70, 200),
    (255, 122, 70),
]  # the wallpaper: blue, violet, pink, orange
WHITE, SOFT, FAINT, TRACK, GOOD, BAD = (
    (240, 240, 245),
    (178, 178, 192),
    (134, 134, 152),
    (70, 70, 86),
    (64, 206, 160),
    (255, 92, 92),
)
SPIN = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"


def sgr(c, bold=False):
    if TRUE:
        k = "38;2;%d;%d;%d" % c
    else:
        k = "38;5;%d" % (
            16 + 36 * round(c[0] / 51) + 6 * round(c[1] / 51) + round(c[2] / 51)
        )
    return f"\033[0;{'1;' if bold else ''}{k}m"


def blend(t, light=1.0):
    t = min(max(t, 0), 1) * (len(STOPS) - 1)
    i = min(int(t), len(STOPS) - 2)
    f = t - i
    return tuple(int((a + (b - a) * f) * light) for a, b in zip(STOPS[i], STOPS[i + 1]))


def paint(text, start=0.0, end=1.0, bold=False):
    return (
        "".join(
            sgr(blend(start + (end - start) * i / max(len(text) - 1, 1)), bold) + ch
            for i, ch in enumerate(text)
        )
        + "\033[0m"
    )


def text(s, c=WHITE, bold=False):
    return sgr(c, bold) + s + "\033[0m"


def width(s):
    return len(re.sub(r"\033\[[0-9;]*m", "", s))


def pad(s, n):
    return s + " " * max(0, n - width(s))


def clock(s):
    return "%d:%02d" % divmod(int(max(s, 0)), 60)


def bar(part, w, start=0.0, end=1.0):
    full = part * w
    out = ""
    for i in range(w):
        out += sgr(
            blend(start + (end - start) * i / max(w - 1, 1)) if i < full else TRACK
        ) + ("━" if i + 0.5 < full or i >= full else "╸")
    return out + "\033[0m"


def wave(w, h, t, lit):
    """The lab's wallpaper in dots. Everything left of `lit` (0 to 1) is in color."""
    cells = [[0] * w for _ in range(h)]
    dots = ((1, 8), (2, 16), (4, 32), (64, 128))
    H = h * 4
    for line in range(7):
        depth = line / 6
        top = H * (0.30 + 0.62 * depth)
        size = H * (0.13 + 0.14 * depth)
        for x in range(w * 2):
            y = int(
                top
                + size
                * (
                    math.sin(x * 0.045 + line * 0.55 + t * 1.1)
                    + 0.5 * math.sin(x * 0.021 - t * 0.7 + line)
                )
            )
            if 0 <= y < H:
                cells[y // 4][x // 2] |= dots[y % 4][x % 2]
    rows = []
    for r, row in enumerate(cells):
        out, last = "", None
        for x, bits in enumerate(row):
            p = x / max(w - 1, 1)
            c = blend(p, 0.72 + 0.28 * r / max(h - 1, 1)) if p <= lit else (52, 52, 66)
            if bits and c != last:
                out += sgr(c)
                last = c
            out += chr(0x2800 + bits) if bits else " "
        rows.append(out + "\033[0m")
    return rows


class Screen:
    def __enter__(self):
        self.fd = sys.stdin.fileno()
        self.old = termios.tcgetattr(self.fd)
        tty.setcbreak(self.fd)
        self.put("\033[?1049h\033[?25l")
        return self

    def __exit__(self, *_):
        termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old)
        self.put("\033[0m\033[?25h\033[?1049l")

    def put(self, s):
        print(s, end="", flush=True)

    def size(self):
        s = os.get_terminal_size(self.fd)
        return s.columns, s.lines

    def draw(self, rows):
        w, h = self.size()
        rows = rows[:h]
        self.put(
            "\033[?2026h\033[H"
            + "\r\n".join(r + "\033[0m\033[K" for r in rows)
            + "\033[J\033[?2026l"
        )

    def key(self, wait):
        if not select.select([self.fd], [], [], wait)[0]:
            return ""
        raw = os.read(self.fd, 1)
        if not raw:
            raise SystemExit("Terminal closed")
        if raw == b"\033":
            while len(raw) < 3 and select.select([self.fd], [], [], 0.035)[0]:
                raw += os.read(self.fd, 1)
        k = raw.decode(errors="ignore")
        return {
            "\033[A": "up",
            "\033OA": "up",
            "k": "up",
            "\033[B": "down",
            "\033OB": "down",
            "j": "down",
            "\t": "down",
            "\r": "enter",
            "\n": "enter",
            " ": "space",
            "\033": "esc",
        }.get(k, k.lower())


def frame(w):
    return min(w - 4, 120)


def top(w, t, lit, right=("", ""), h=4):
    W = frame(w)
    L = "  "
    rows = [""]
    for i, logo in enumerate(LOGO):
        r = right[i] if i < len(right) and width(logo) + width(right[i]) < W else ""
        rows.append(L + pad(paint(logo), W - width(r)) + r)
    return rows + [L + r for r in wave(W, h, t, lit)]


def tint(label):
    return paint(label) if COLOR else label


def banner(info):
    print()
    for line in LOGO:
        print("  " + tint(line))
    print("  " + info + "\n")


def rich():
    w, h = shutil.get_terminal_size()
    return COLOR and w >= 64 and h >= 20


def choose(info, mode, ask_mode, catalog, defaults, distro, mcp):
    start = time.monotonic()
    stage = "mode" if ask_mode else "sections"
    at = int(mode == "desktop") if ask_mode else 0
    picked = None
    with Screen() as screen:
        while True:
            w, h = screen.size()
            W = frame(w)
            t = time.monotonic() - start
            if stage == "mode":
                question = "How will you use this machine?"
                items = [
                    ("Server", "Terminal apps and shell settings"),
                    (
                        "Desktop",
                        "Terminal and graphical apps, including desktop settings",
                    ),
                ]
                note = "↑ ↓ Move    Enter Continue    Esc Cancel"
            else:
                standard = defaults(mode, distro)
                if picked is None:
                    picked = set(standard)
                    if mcp:
                        picked.add("MCP")
                items = [
                    (name, ", ".join(row[3] for row in catalog[name]))
                    for name in [*standard, "MCP"]
                ]
                question = f"Choose sections · {mode} · {len(picked)} selected"
                note = "↑ ↓ Move   Space Toggle   A All   Enter Review   Esc " + (
                    "Back" if ask_mode else "Cancel"
                )
                if not picked:
                    note = "Select at least one section to continue."
            tall = max(0, min(8, h - 8 - 2 * len(items)))
            rows = top(w, t, min(1, t / 0.9), (text(info, SOFT), ""), tall) + [
                "",
                "  " + text(question, WHITE, True),
                "",
            ]
            for i, (name, about) in enumerate(items):
                me = i == at
                edge = sgr(blend(i / max(1, len(items) - 1) * 0.8)) + (
                    "▌ " if me else "  "
                )
                mark = "" if stage == "mode" else ("● " if name in picked else "○ ")
                rows.append("  " + edge + mark + text(name, WHITE if me else SOFT, me))
                rows.append("  " + edge + text(about[: W - 3], SOFT if me else FAINT))
            rows += ["", "  " + text(note[:W], FAINT)]
            screen.draw(rows)
            key = screen.key(0.07)
            if key in ("q", "esc"):
                if key == "esc" and stage == "sections" and ask_mode:
                    stage, at, picked = "mode", int(mode == "desktop"), None
                    continue
                raise SystemExit("Cancelled")
            if key in ("up", "down"):
                at = (at + (1 if key == "down" else -1)) % len(items)
            elif stage == "mode" and key == "enter":
                mode = ("server", "desktop")[at]
                stage, at = "sections", 0
            elif stage == "sections":
                if key == "space":
                    picked.symmetric_difference_update([items[at][0]])
                elif key == "a":
                    picked = (
                        set()
                        if len(picked) == len(items)
                        else {name for name, _ in items}
                    )
                elif key == "enter" and picked:
                    return mode, [name for name, _ in items if name in picked]


def draw(state):
    groups = state["groups"]
    finished = set(state["done"]) | (set(state["errors"]) - {"Installer"})
    total = sum(map(len, groups.values()))
    if not rich():
        active = ", ".join(state["running"]) or state["phase"]
        print(f"[{len(finished)}/{total}] {active}", flush=True)
        return
    w, h = shutil.get_terminal_size()
    W = frame(w)
    now = state.get("end") or time.time()
    elapsed = now - state["start"]
    shown = len(finished) / total
    names = list(groups)
    half = (len(names) + 1) // 2
    two = W >= 70
    col = (W - 4) // 2 if two else W
    tall = min(
        9, max(1, h - 10 - (half if two else len(names)) - len(state["running"]))
    )
    rows = top(
        w,
        elapsed,
        shown,
        (paint(f"{shown:.0%}", shown, shown, True), text(clock(elapsed), SOFT)),
        tall,
    )
    rows += [
        "  " + bar(shown, W),
        "  "
        + text(
            f"{len(finished)} of {total}  ·  {len(state['errors'])} failed  ·  {state['phase']}",
            SOFT,
        ),
        "",
    ]

    def line(g):
        items = groups[g]
        a, b = len(finished.intersection(items)), len(items)
        bad = set(state["errors"]).intersection(items)
        p = a / b
        i = names.index(g) / max(len(names) - 1, 1)
        full = a == b
        mark = text("✗ " if bad else "✓ ", BAD if bad else GOOD) if full else "  "
        return (
            mark
            + pad(text(g, WHITE if 0 < p < 1 else SOFT), 18)
            + bar(p, max(col - 27, 6), i * 0.7, i * 0.7 + 0.3)
            + text(f" {a:>2}/{b:<2}", SOFT if a else FAINT)
        )

    if two:
        for i in range(half):
            rows.append(
                "  "
                + pad(line(names[i]), col + 4)
                + (line(names[i + half]) if i + half < len(names) else "")
            )
    else:
        rows += ["  " + line(g) for g in names]
    rows.append("")
    for i, name in enumerate(state["running"]):
        age = now - state["started"][name]
        rows.append(
            "  "
            + paint(SPIN[(int(now * 11) + i) % 10], 0.3, 1)
            + " "
            + text(name[: W - 13])
            + text("  " + clock(age), FAINT)
        )
    hint = (
        "Ctrl+B then D to detach   ·   ./install.sh --attach"
        if os.getenv("KC_SESSION")
        else state["info"]
    )
    rows = rows[: h - 3] + ["", "  " + text(hint[:W], SOFT)]
    print("\033[H" + "\n".join(row + "\033[K" for row in rows) + "\033[J", flush=True)


def summary(state):
    print(
        f"\n{state['phase']} · {len(state['done'])} succeeded · {len(state['errors'])} failed"
    )
    if state["running"]:
        print("Active:", ", ".join(state["running"]))
    for key, reason in state["errors"].items():
        print(f"  ✗ {key} — {reason}")
    if state.get("end"):
        pending = [
            k
            for items in state["groups"].values()
            for k in items
            if k not in state["done"] and k not in state["errors"]
        ]
        if pending:
            print("Skipped:", ", ".join(pending))
    print("Log: ~/.local/share/kaliconfig/install.log", flush=True)
