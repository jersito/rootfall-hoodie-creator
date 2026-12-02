"""Builds data/banner.json and the print masks in art/hi from the game's ClanBanner + Dyes modules.

  python3 tools/fetch_art.py <rootfall worktree>

Shapes and icons are flat white silhouettes, so the public 420 px asset thumbnails are upscaled into smooth print masks."""

import json
import re
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
HI = 4


def parse(src: Path) -> dict:
    banner = (src / "src/shared/ClanBanner.luau").read_text()
    dyes = (src / "src/shared/Dyes.luau").read_text()
    row = re.compile(r'\{ n = (\d+), id = "([^"]+)", name = "([^"]+)", image = "rbxassetid://(\d+)"')
    block = lambda name: banner.split(f"ClanBanner.{name} = {{", 1)[1].split("\n}", 1)[0]
    shapes = [dict(n=int(n), id=i, name=nm, asset=a) for n, i, nm, a in row.findall(block("SHAPES"))]
    icons = [dict(n=int(n), id=i, name=nm, asset=a) for n, i, nm, a in row.findall(block("ICONS"))]
    dye_row = re.compile(r'\{ n = (\d+), id = "([^"]+)", name = "([^"]+)", color = \{ (\d+), (\d+), (\d+) \}')
    dye_list = [dict(n=int(n), id=i, name=nm, rgb=[int(r), int(g), int(b)]) for n, i, nm, r, g, b in dye_row.findall(dyes)]
    return {"shapes": shapes, "icons": icons, "dyes": dye_list}


def thumbs(ids: list[str]) -> dict[str, str]:
    out = {}
    for _ in range(10):
        q = ",".join(i for i in ids if i not in out)
        if not q:
            break
        url = f"https://thumbnails.roblox.com/v1/assets?assetIds={q}&returnPolicy=PlaceHolder&size=420x420&format=Png&isCircular=false"
        for d in json.load(urllib.request.urlopen(url))["data"]:
            if d["state"] == "Completed":
                out[str(d["targetId"])] = d["imageUrl"]
        time.sleep(3)
    return out


def smooth(raw: Path, dst: Path):
    a = Image.open(raw).convert("RGBA").split()[3]
    w, h = a.size
    big = a.resize((w * HI, h * HI), Image.LANCZOS).filter(ImageFilter.GaussianBlur(HI * 0.6))
    big.point(lambda v: 0 if v < 100 else 255 if v > 156 else int((v - 100) * 255 / 56)).save(dst)


def main():
    data = parse(Path(sys.argv[1]).expanduser())
    (ROOT / "data/banner.json").write_text(json.dumps(data, indent=1))
    items = [("shape", s) for s in data["shapes"]] + [("icon", i) for i in data["icons"]]
    urls = thumbs([it["asset"] for _, it in items])
    for kind, it in items:
        raw = ROOT / "art/raw" / f"{kind}_{it['id']}.png"
        if not raw.exists():
            urllib.request.urlretrieve(urls[it["asset"]], raw)
        smooth(raw, ROOT / "art/hi" / f"{kind}_{it['id']}.png")
    print(len(data["shapes"]), "shapes", len(data["icons"]), "icons", len(data["dyes"]), "dyes")


if __name__ == "__main__":
    main()
