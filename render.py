"""Print files for a hoodie design, one PNG per Printify print area (bp 77): front, back, left_sleeve, right_sleeve.

  python3 render.py <code> [out_prefix]          e.g. python3 render.py 8-11-b3-s2B order123
  python3 render.py --web                        sleeve pattern previews for the site (web/art/sleeve_*.png)

The site sends the same <code>: <icon>-<colour>, then -b<icon> for a back icon, then -s<pattern><L|B> for sleeves
(L = left arm only, B = both). Icon and colour numbers are the game's ClanBanner icon and dye numbers."""

from __future__ import annotations

import json
import math
import re
import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "data/banner.json").read_text())
ICONS = {i["n"]: i for i in DATA["icons"]}
DYES = {d["n"]: d for d in DATA["dyes"]}
FRONT = (2919, 1944)
BACK = (3033, 2528)
SLEEVE = (1181, 4423)
SLEEVE_BAND = 0.46
FILL = 0.85
PATTERNS = {1: ("column", "Icon column"), 2: ("vine", "Root vine"), 3: ("stars", "Starfall"), 4: ("snow", "Snowflakes"),
            5: ("paws", "Paw trail"), 6: ("night", "Moon and stars"), 7: ("forest", "Forest"), 8: ("hearts", "Hearts")}
CODE = re.compile(r"^(\d+)-(\d+)(?:-b(\d+))?(?:-s(\d+)([LB]))?$")


def decode(code: str):
    m = CODE.match(str(code).strip())
    if not m:
        return None
    icon, fg, back, pattern, arms = m.groups()
    look = {"icon": int(icon), "fg": int(fg), "back": int(back) if back else None,
            "pattern": int(pattern) if pattern else None, "arms": arms}
    if look["icon"] not in ICONS or look["fg"] not in DYES or (back and look["back"] not in ICONS) or (pattern and look["pattern"] not in PATTERNS):
        return None
    return look


@lru_cache(None)
def icon_mask(icon_id: str) -> Image.Image:
    m = Image.open(ROOT / "art/hi" / f"icon_{icon_id}.png").convert("L")
    return m.crop(m.getbbox())


def ink(mask: Image.Image, fg: int) -> Image.Image:
    out = Image.new("RGBA", mask.size, tuple(DYES[fg]["rgb"]) + (255,))
    out.putalpha(mask)
    return out


def centred(size, icon: int, fg: int, fill: float = FILL) -> Image.Image:
    sheet = Image.new("RGBA", size, (0, 0, 0, 0))
    m = icon_mask(ICONS[icon]["id"]).copy()
    side = round(size[1] * fill)
    m.thumbnail((side, side), Image.LANCZOS)
    art = ink(m, fg)
    sheet.paste(art, ((size[0] - art.width) // 2, (size[1] - art.height) // 2), art)
    return sheet


def stamp(sheet: Image.Image, mask: Image.Image, cx: float, cy: float, size: float, angle: float = 0):
    m = mask.copy()
    m.thumbnail((round(size), round(size)), Image.LANCZOS)
    if angle:
        m = m.rotate(angle, Image.BICUBIC, expand=True)
    layer = Image.new("L", sheet.size, 0)
    layer.paste(m, (round(cx - m.width / 2), round(cy - m.height / 2)))
    sheet.paste(ImageChops.lighter(sheet, layer))


def stroke(draw: ImageDraw.ImageDraw, pts, width: float):
    r = width / 2
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        draw.line((x0, y0, x1, y1), fill=255, width=round(width))
    for x, y in pts:
        draw.ellipse((x - r, y - r, x + r, y + r), fill=255)


@lru_cache(None)
def snowflake(side: int = 800) -> Image.Image:
    im = Image.new("L", (side, side), 0)
    d = ImageDraw.Draw(im)
    c, arm, w = side / 2, side * 0.46, side * 0.085
    for k in range(6):
        a = math.radians(90 + k * 60)
        ux, uy = math.cos(a), -math.sin(a)
        stroke(d, [(c, c), (c + ux * arm, c + uy * arm)], w)
        for at, ln in ((0.5, 0.24), (0.75, 0.16)):
            bx, by = c + ux * arm * at, c + uy * arm * at
            for turn in (-50, 50):
                b = a + math.radians(turn)
                stroke(d, [(bx, by), (bx + math.cos(b) * side * ln, by - math.sin(b) * side * ln)], w * 0.85)
    d.ellipse((c - w * 1.3, c - w * 1.3, c + w * 1.3, c + w * 1.3), fill=255)
    return im


def sleeve_mask(pattern: int, icon: int | None = None) -> Image.Image:
    """The pattern runs down the middle of the strip only: the print wraps round the arm, so motifs near the strip's
    edges end up out of sight from the front (checked on Printify's own mockups). It is drawn as one continuous run,
    not stacked copies, so nothing breaks halfway down the arm."""
    W, H = SLEEVE
    w, h = round(W * SLEEVE_BAND), round(H * SLEEVE_BAND) * 2
    art = sleeve_art(pattern, icon).resize((w, h), Image.LANCZOS)
    sheet = Image.new("L", SLEEVE, 0)
    sheet.paste(art, ((W - w) // 2, (H - h) // 2))
    return sheet


def sleeve_art(pattern: int, icon: int | None = None) -> Image.Image:
    W, H = SLEEVE[0], SLEEVE[1] * 2
    sheet = Image.new("L", (W, H), 0)
    I = lambda n: icon_mask(n)
    kind = PATTERNS[pattern][0]
    if kind == "column":
        for i in range(10):
            stamp(sheet, I(ICONS[icon or 1]["id"]), W / 2, H * (i + 0.5) / 10, W * 0.62)
    elif kind == "vine":
        d = ImageDraw.Draw(sheet)
        amp, period, top = W * 0.14, H / 6, H * 0.01
        xy = lambda y: (W / 2 + amp * math.sin(2 * math.pi * (y - top) / period), y)
        stroke(d, [xy(y) for y in range(int(top), int(H - top), 12)], W * 0.07)
        for k in range(1, 24):
            y = top + period * k / 4
            x, _ = xy(y)
            if k % 2:
                side = 1 if k % 4 == 1 else -1
                leaf = I("feather") if side > 0 else ImageOps.mirror(I("feather"))
                stamp(sheet, leaf, x + side * W * 0.15, y - W * 0.05, W * 0.32, -side * 40)
            else:
                side = 1 if k % 4 == 2 else -1
                stamp(sheet, I("flower"), x + side * W * 0.15, y, W * 0.24)
    elif kind in ("stars", "snow"):
        mark = I("star") if kind == "stars" else snowflake()
        for i in range(14):
            big = i % 2 == 0
            if kind == "stars":
                stamp(sheet, mark, W * (0.38 if big else 0.64), H * (i + 0.5) / 14, W * (0.56 if big else 0.34), (-12, 0, 10, 0)[i % 4])
            else:
                stamp(sheet, mark, W * (0.4 if big else 0.62), H * (i + 0.5) / 14, W * (0.52 if big else 0.34), 0 if big else 15)
        for i in range(13):
            stamp(sheet, mark, W * (0.76 if i % 2 == 0 else 0.24) if kind == "stars" else W * (0.82 if i % 2 == 0 else 0.18),
                  H * (i + 1) / 14, W * (0.14 if kind == "stars" else 0.13))
    elif kind == "paws":
        for i in range(16):
            left = i % 2 == 0
            stamp(sheet, I("paw"), W * (0.33 if left else 0.67), H * (i + 0.5) / 16, W * 0.4, 12 if left else -12)
    elif kind == "night":
        stamp(sheet, I("moon"), W / 2, H * 0.045, W * 0.66, 15)
        spots = [(0.3, 0.24, 0.36), (0.7, 0.33, 0.24), (0.42, 0.44, 0.46), (0.74, 0.55, 0.18), (0.3, 0.63, 0.28),
                 (0.64, 0.73, 0.4), (0.28, 0.84, 0.2), (0.6, 0.93, 0.3), (0.8, 0.43, 0.12), (0.2, 0.52, 0.12), (0.82, 0.86, 0.14)]
        bridge = [(0.66, 1.03, 0.36), (0.24, 1.07, 0.14)]
        for x, y, s in spots + bridge + [(x, y + 0.95, s) for x, y, s in spots]:
            stamp(sheet, I("star"), W * x, H * y / 2, W * s)
    elif kind == "forest":
        order = ["pine", "mushroom", "flower", "seed"]
        for i in range(14):
            stamp(sheet, I(order[i % 4]), W * (0.45 if i % 2 == 0 else 0.55), H * (i + 0.5) / 14, W * 0.52)
    elif kind == "hearts":
        for i in range(14):
            big = i % 2 == 0
            stamp(sheet, I("heart"), W * (0.42 if big else 0.6), H * (i + 0.5) / 14, W * (0.54 if big else 0.36), -10 if big else 12)
    return sheet


def prints(look) -> dict[str, Image.Image]:
    out = {"front": centred(FRONT, look["icon"], look["fg"])}
    if look["back"]:
        out["back"] = centred(BACK, look["back"], look["fg"])
    if look["pattern"]:
        strip = ink(sleeve_mask(look["pattern"], look["icon"]), look["fg"])
        out["left_sleeve"] = strip
        if look["arms"] == "B":
            out["right_sleeve"] = strip
    return out


def web_previews():
    for n, (pid, _) in PATTERNS.items():
        if pid == "column":
            continue
        m = sleeve_mask(n).resize((SLEEVE[0] // 4, SLEEVE[1] // 4), Image.LANCZOS)
        im = Image.new("RGBA", m.size, (255, 255, 255, 255))
        im.putalpha(m)
        im.save(ROOT / "web/art" / f"sleeve_{pid}.png", optimize=True)
        print("web/art/sleeve_%s.png" % pid)


def main():
    if "--web" in sys.argv:
        return web_previews()
    if len(sys.argv) < 2 or not (look := decode(sys.argv[1])):
        raise SystemExit(__doc__)
    prefix = sys.argv[2] if len(sys.argv) > 2 else "print"
    for area, im in prints(look).items():
        im.save(f"{prefix}_{area}.png", dpi=(300, 300))
        print(f"{prefix}_{area}.png", im.size)


if __name__ == "__main__":
    main()
