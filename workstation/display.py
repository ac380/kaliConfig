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


def dashboard(info, groups):
    start = time.monotonic()
    total = sum(len(items) for items in groups.values())
    done = 0

    def draw(label):
        width = min(74, shutil.get_terminal_size().columns - 5)
        if not COLOR or width < 46:
            print(f"[{done}/{total}] {label}", flush=True)
            return
        print("\033[2J\033[H", end="")
        banner(info)
        for row in range(5):
            wave = ""
            for x in range(width):
                y = 2 + 1.8 * math.sin(x * 9 / width + done * 0.4)
                wave += "⣿⠶⠒·  "[min(5, int(abs(row - y) * 2))]
            print("  " + tint(wave))
        n = width * done // total
        print("  " + tint("━" * n) + "─" * (width - n))
        print(
            f"  {done / total:4.0%}    {label}   ·   {int(time.monotonic() - start)}s\n"
        )
        count = done
        for group, items in groups.items():
            current = min(max(count, 0), len(items))
            n = 20 * current // len(items)
            print(
                f"  {group:15}"
                + tint("━" * n)
                + "·" * (20 - n)
                + f"  {current}/{len(items)}"
            )
            count -= len(items)
        print("\n  ~/.local/share/kaliconfig/install.log", flush=True)

    for items in groups.values():
        for item in items:
            draw(item)
            yield item
            done += 1
    draw("Ready")
