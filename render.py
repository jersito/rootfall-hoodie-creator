"""Icon print file for the front of the hoodie (Printify bp 77 front area).

  python3 render.py <icon>-<colour> [out.png]
  python3 render.py <icon> <colour> [out.png]

Icon and colour numbers are the game's ClanBanner icon and dye numbers, the site sends the same <icon>-<colour> code."""

import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "data/banner.json").read_text())
ICONS = {i["n"]: i for i in DATA["icons"]}
DYES = {d["n"]: d for d in DATA["dyes"]}
FRONT = (2919, 1944)
FILL = 0.85


def decode(code: str):
    try:
        icon, fg = (int(p) for p in str(code).split("-"))
    except ValueError:
        return None
    return (icon, fg) if icon in ICONS and fg in DYES else None


def icon_art(look, side: int) -> Image.Image:
    icon, fg = look
    m = Image.open(ROOT / "art/hi" / f"icon_{ICONS[icon]['id']}.png").convert("L")
    m.thumbnail((side, side), Image.LANCZOS)
    out = Image.new("RGBA", m.size, tuple(DYES[fg]["rgb"]) + (255,))
    out.putalpha(m)
    return out


def front_print(look, fill: float = FILL) -> Image.Image:
    sheet = Image.new("RGBA", FRONT, (0, 0, 0, 0))
    art = icon_art(look, round(FRONT[1] * fill))
    sheet.paste(art, ((FRONT[0] - art.width) // 2, (FRONT[1] - art.height) // 2), art)
    return sheet


def main():
    args = [a for a in sys.argv[1:] if not a.endswith(".png")]
    out = next((a for a in sys.argv[1:] if a.endswith(".png")), "front.png")
    look = decode(args[0] if len(args) == 1 else "-".join(args[:2]))
    if look is None:
        raise SystemExit("not a valid icon look")
    front_print(look).save(out, dpi=(300, 300))
    print(out, f"{look[0]}-{look[1]}")


if __name__ == "__main__":
    main()
