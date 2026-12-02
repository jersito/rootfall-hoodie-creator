"""Clan banner art for print, drawn the way the game's GuildUI badge draws it.

  python3 render.py <code> [out.png]             front print file (Printify bp 77 front area)
  python3 render.py <shape> <icon> <bg> <fg> [out.png]

A look is encoded exactly like shared/ClanBanner.encode, so the code a player sees on the site is the in game number."""

import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "data/banner.json").read_text())
SHAPES = {s["n"]: s for s in DATA["shapes"]}
ICONS = {i["n"]: i for i in DATA["icons"]}
DYES = {d["n"]: d for d in DATA["dyes"]}
FRONT = (2919, 1944)
ICON_Y = 0.42
ICON_SIZE = 0.62


def encode(shape: int, icon: int, bg: int, fg: int) -> int:
    return shape + icon * 4 + bg * 1024 + fg * 262144


def decode(v: int):
    if not isinstance(v, int) or v < 0 or v >= 2 ** 26:
        return None
    look = (v & 3, (v >> 2) & 255, (v >> 10) & 255, (v >> 18) & 255)
    shape, icon, bg, fg = look
    if shape not in SHAPES or icon not in ICONS or bg not in DYES or fg not in DYES or bg == fg:
        return None
    return look


def _mask(kind: str, item: dict, size: tuple[int, int]) -> Image.Image:
    m = Image.open(ROOT / "art/hi" / f"{kind}_{item['id']}.png").convert("L")
    m.thumbnail(size, Image.LANCZOS)
    return m


def banner(look, height: int) -> Image.Image:
    shape, icon, bg, fg = look
    w, h = height // 2, height
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cloth = _mask("shape", SHAPES[shape], (w, h))
    out.paste(Image.new("RGBA", cloth.size, tuple(DYES[bg]["rgb"]) + (255,)), ((w - cloth.width) // 2, (h - cloth.height) // 2), cloth)
    side = round(w * ICON_SIZE)
    mark = _mask("icon", ICONS[icon], (side, side))
    cx, cy = w / 2, h * ICON_Y
    layer = Image.new("RGBA", out.size, (0, 0, 0, 0))
    layer.paste(Image.new("RGBA", mark.size, tuple(DYES[fg]["rgb"]) + (255,)), (round(cx - mark.width / 2), round(cy - mark.height / 2)), mark)
    clip = Image.new("L", out.size, 0)
    clip.paste(cloth, ((w - cloth.width) // 2, (h - cloth.height) // 2))
    layer.putalpha(Image.composite(layer.split()[3], Image.new("L", out.size, 0), clip))
    return Image.alpha_composite(out, layer)


def front_print(look, fill: float = 1.0) -> Image.Image:
    sheet = Image.new("RGBA", FRONT, (0, 0, 0, 0))
    b = banner(look, round(FRONT[1] * fill))
    sheet.paste(b, ((FRONT[0] - b.width) // 2, (FRONT[1] - b.height) // 2), b)
    return sheet


def main():
    args = [a for a in sys.argv[1:] if not a.endswith(".png")]
    out = next((a for a in sys.argv[1:] if a.endswith(".png")), "front.png")
    look = decode(int(args[0])) if len(args) == 1 else tuple(int(a) for a in args[:4])
    if look is None or decode(encode(*look)) is None:
        raise SystemExit("not a valid banner look")
    front_print(look).save(out, dpi=(300, 300))
    print(out, encode(*look))


if __name__ == "__main__":
    main()
