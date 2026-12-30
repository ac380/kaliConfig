"""Small terminal dashboard. Plain output for logs and narrow windows."""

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


def tint(text):
    if not COLOR:
        return text
    palette = [39, 75, 69, 105, 141, 171, 207, 204, 209]
    return (
        "".join(
            f"\033[38;5;{palette[i * len(palette) // len(text)]}m{c}"
            for i, c in enumerate(text)
        )
        + "\033[0m"
    )


def banner(info):
    print()
    for line in LOGO:
        print("  " + tint(line))
    print("  " + info + "\n")


def draw(state):
    groups = state["groups"]
    finished = set(state["done"]) | (set(state["errors"]) - {"Installer"})
    total = sum(map(len, groups.values()))
    elapsed = int((state.get("end") or time.time()) - state["start"])
    width = min(78, shutil.get_terminal_size().columns - 5)
    active = ", ".join(state["running"]) or state["phase"]
    if not COLOR or width < 46:
        print(f"[{len(finished)}/{total}] {active}", flush=True)
        return
    print("\033[H\033[2J", end="")
    banner(state["info"])
    now = time.monotonic()
    for r in range(5):
        wave = "".join(
            "⣿⠶⠒·  "[
                min(5, int(abs(r - 2 - 1.8 * math.sin(x * 9 / width + now * 2)) * 2))
            ]
            for x in range(width)
        )
        print("  " + tint(wave))
    n = width * len(finished) // total
    print("  " + tint("━" * n) + "─" * (width - n))
    print(
        f"  {len(finished) / total:4.0%}    {elapsed // 60:02}:{elapsed % 60:02}   ·   {len(state['errors'])} failed\n"
    )
    for group, items in groups.items():
        current = len(finished.intersection(items))
        n = 20 * current // len(items)
        failed = len(set(state["errors"]).intersection(items))
        print(
            f"  {group:15}"
            + tint("━" * n)
            + "·" * (20 - n)
            + f"  {current}/{len(items)}"
            + (f"  ! {failed}" if failed else "")
        )
    print("\n  " + tint("⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"[int(now * 8) % 10]) + "  " + active, flush=True)
    if os.getenv("KC_SESSION"):
        print("  Ctrl+B then D to detach   ·   ./install.sh --attach", flush=True)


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
