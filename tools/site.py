"""Home page assets: python3 site.py hero | game | shop"""
import io
import json
import sys
import urllib.request
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

WEB = Path(__file__).resolve().parent.parent / "web"
OUT = WEB / "img"
STORE = "https://rkht61-aa.myshopify.com"
INGAME = Path.home() / "Projects/rootfall-survival/marketing/detail_page_ingame"
HERO = [("light_pink", "platafairy", "Wine"), ("royal", "shoot", "Gold"), ("irish_green", "fox", "Cream")]


def cut_out(photo):
    rgb = photo.convert("RGB")
    probe = rgb.copy()
    for xy in [(0, 0), (rgb.width - 1, 0), (0, rgb.height - 1), (rgb.width - 1, rgb.height - 1)]:
        ImageDraw.floodfill(probe, xy, (255, 0, 255), thresh=60)
    r, g, b = probe.split()
    bg = ImageChops.multiply(r.point(lambda v: 255 if v == 255 else 0), ImageChops.multiply(g.point(lambda v: 255 if v == 0 else 0), b.point(lambda v: 255 if v == 255 else 0)))
    alpha = ImageChops.invert(bg).filter(ImageFilter.MinFilter(7)).filter(ImageFilter.GaussianBlur(1))
    out = rgb.convert("RGBA")
    out.putalpha(alpha)
    return out


def hero():
    banner = json.loads((WEB / "banner.json").read_text())
    area = json.loads((WEB / "hoodies/area.json").read_text())
    dyes = {d["name"]: d for d in banner["dyes"]}
    x0, y0, x1, y1 = area["box"]
    s = round((y1 - y0) * 0.85)
    for n, (photo, icon, colour) in enumerate(HERO, 1):
        img = cut_out(Image.open(WEB / f"hoodies/{photo}.jpg"))
        mark = Image.open(WEB / f"art/icon_{icon}.png").convert("RGBA")
        mark.thumbnail((s, s), Image.LANCZOS)
        fill = Image.new("RGBA", mark.size, tuple(dyes[colour]["rgb"]) + (255,))
        fill.putalpha(mark.getchannel("A"))
        img.alpha_composite(fill, ((x0 + x1 - mark.width) // 2, (y0 + y1 - mark.height) // 2))
        img = img.crop(img.getbbox())
        img.thumbnail((760, 760), Image.LANCZOS)
        img.save(OUT / f"hero_{n}.webp", quality=86)


def game():
    for name in ["hero_a", "build_a", "castle_a", "pets_a", "boss_a", "forest_a"]:
        img = Image.open(INGAME / f"{name}.png").convert("RGB")
        img.thumbnail((1280, 720), Image.LANCZOS)
        img.save(OUT / f"game_{name.split('_')[0]}.jpg", quality=80, optimize=True)


def shop():
    req = urllib.request.Request(f"{STORE}/products.json?limit=250", headers={"User-Agent": "Mozilla/5.0"})
    items = []
    for p in json.load(urllib.request.urlopen(req))["products"]:
        prices = sorted({float(v["price"]) for v in p["variants"]})
        items.append({"title": p["title"].replace("Rootfall ", ""), "type": p["product_type"], "url": f"{STORE}/products/{p['handle']}",
                      "image": p["images"][0]["src"] if p["images"] else "", "from": prices[0], "range": len(prices) > 1})
    (WEB / "shop.json").write_text(json.dumps(items, indent=1))
    print(len(items), "products")


{"hero": hero, "game": game, "shop": shop}[sys.argv[1]]()
