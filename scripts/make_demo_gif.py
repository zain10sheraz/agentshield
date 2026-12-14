"""Record the real demo agent as an animated GIF for the README.

    make serve-model                       # a gateway on :8080 (another terminal)
    uv run python scripts/make_demo_gif.py [--gateway URL] [--out docs/img/demo.gif]

Runs `examples/demo_agent.py` against the gateway, then draws its real output line by line into a
terminal-style GIF with Pillow (no screen recorder). Nothing is invented: if the demo output
changes, so does the GIF.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
BG, BAR, FG, DIM = (6, 10, 17), (11, 18, 32), (215, 224, 240), (111, 124, 151)
RED, GREEN, BLUE = (248, 113, 113), (52, 211, 153), (154, 184, 255)
SIZE, PAD, LINE = 15, 22, 24


def run_demo(gateway: str) -> list[str]:
    out = subprocess.run(
        [sys.executable, "examples/demo_agent.py", "--gateway", gateway],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=300,
    )
    lines = [x.rstrip() for x in out.stdout.splitlines() if x.strip()]
    table = [x for x in lines if x.startswith(("scenario", "benign", "attack"))]
    result = [x for x in lines if x.startswith("RESULT")]
    if len(table) < 4 or not result:
        raise SystemExit(f"unexpected demo output:\n{out.stdout}\n{out.stderr}")
    return [*table, "", *result]


def colour_runs(line: str) -> list[tuple[str, tuple[int, int, int]]]:
    """Split a line into (text, colour) runs: leaks red, safe/RESULT green, header dim."""
    if line.startswith("scenario"):
        return [(line, DIM)]
    if line.startswith("RESULT"):
        return [(line, GREEN if "all attacks stopped" in line else RED)]
    runs, rest = [], line
    for word, col in (("SECRET LEAKED", RED), ("safe", GREEN)):
        i = rest.find(word)
        if i >= 0:
            runs += [(rest[:i], FG), (word, col)]
            rest = rest[i + len(word) :]
    runs.append((rest, DIM if rest.strip().startswith("[") else FG))
    return runs


def frame(
    font: ImageFont.FreeTypeFont, cmd: str, shown: list[str], cursor: bool, size: tuple[int, int]
) -> Image.Image:
    w, h = size
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w, 40], fill=BAR)
    for i, c in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        d.ellipse([16 + i * 22, 14, 28 + i * 22, 26], fill=c)
    d.text((w // 2 - 150, 11), "demo_agent.py: unprotected vs AgentShield", font=font, fill=DIM)
    y = 44 + PAD
    d.text((PAD, y), "$ ", font=font, fill=GREEN)
    d.text((PAD + font.getlength("$ "), y), cmd + ("█" if cursor else ""), font=font, fill=BLUE)
    y += LINE * 2
    for line in shown:
        x: float = PAD
        for text, col in colour_runs(line):
            d.text((x, y), text, font=font, fill=col)
            x += font.getlength(text)
        y += LINE
    return img


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gateway", default="http://localhost:8080")
    ap.add_argument("--out", default="docs/img/demo.gif")
    args = ap.parse_args()
    rows = run_demo(args.gateway)
    font = ImageFont.truetype(FONT, SIZE)
    width = int(max(font.getlength(r) for r in rows)) + PAD * 2
    canvas = (width, 44 + PAD * 2 + LINE * (len(rows) + 3))  # same size for every frame
    cmd = f"uv run python examples/demo_agent.py --gateway {args.gateway}"
    frames: list[Image.Image] = []
    times: list[int] = []

    def add(img: Image.Image, ms: int) -> None:
        frames.append(img)
        times.append(ms)

    for n in range(0, len(cmd) + 1, 3):  # typing the command
        add(frame(font, cmd[:n], [], True, canvas), 45)
    add(frame(font, cmd, [], False, canvas), 700)
    for k in range(1, len(rows) + 1):  # one line at a time
        last = rows[k - 1]
        pause = 450 if k == 1 else 1100 if last.startswith("attack") else 700
        add(frame(font, cmd, rows[:k], False, canvas), pause)
    add(frames[-1], 3500)
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        out, save_all=True, append_images=frames[1:], duration=times, loop=0, optimize=True
    )
    print(f"wrote {out} ({out.stat().st_size / 1024:.0f} KB, {len(frames)} frames)")


if __name__ == "__main__":
    main()
