"""Blank hoodie photos for the site preview, plus where the front print area sits on them.

  python3 tools/mockups.py

Makes two throwaway unpublished Printify drafts (blank front, front area filled solid), saves their front mockups to
web/hoodies/, measures the print rectangle, deletes both drafts. Drafts cost nothing and never reach the store."""

import base64
import io
import json
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
KEY = (Path.home() / "Projects/rootfall-survival/printify_key.txt").read_text().strip()
SHOP = 29568748
BP, PP = 77, 99
COLOURS = ["Ash", "Azalea", "Black", "Carolina Blue", "Charcoal", "Cherry Red", "Dark Chocolate", "Dark Heather",
           "Forest Green", "Garnet", "Gold", "Heliconia", "Indigo Blue", "Irish Green", "Light Blue", "Light Pink", "Maroon",
           "Military Green", "Mint Green", "Navy", "Old Gold", "Orange", "Orchid", "Purple", "Red", "Royal", "Safety Orange",
           "Sand", "Sapphire", "Antique Sapphire", "Sport Grey", "Violet", "White"]
SIZE = "M"
SIZES = ["S", "M", "L", "XL", "2XL", "3XL"]


def api(path, method="GET", body=None):
    req = urllib.request.Request("https://api.printify.com/v1/" + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json",
                                          "User-Agent": "rootfall-hoodie-creator"})
    raw = urllib.request.urlopen(req).read()
    return json.loads(raw) if raw.strip() else {}


def upload(img: Image.Image, name: str) -> str:
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return api("uploads/images.json", "POST", {"file_name": name, "contents": base64.b64encode(buf.getvalue()).decode()})["id"]


def draft(title: str, position: str, image_id: str, variants: list[int], scale: float) -> str:
    body = {"title": title, "description": "temporary, deleted by tools/mockups.py", "blueprint_id": BP, "print_provider_id": PP,
            "variants": [{"id": v, "price": 9999, "is_enabled": True} for v in variants],
            "print_areas": [{"variant_ids": variants, "placeholders": [
                {"position": position, "images": [{"id": image_id, "x": 0.5, "y": 0.5, "scale": scale, "angle": 0}]}]}]}
    return api(f"shops/{SHOP}/products.json", "POST", body)["id"]


def fronts(pid: str, names: dict[int, str]) -> dict[str, Image.Image]:
    for _ in range(30):
        p = api(f"shops/{SHOP}/products/{pid}.json")
        got = {}
        for im in p["images"]:
            if "camera_label=front" in im["src"] and not im["src"].endswith("front-2"):
                for v in im["variant_ids"]:
                    if v in names and names[v] not in got:
                        got[names[v]] = im["src"]
        if len(got) == len(names) or (got and _ >= 8):
            print("no front mockup for", sorted(set(names.values()) - set(got)))
            return {c: Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})).read())).convert("RGB") for c, u in got.items()}
        time.sleep(5)
    raise SystemExit("mockups never showed up")


def in_stock() -> dict[int, str]:
    vs = api(f"catalog/blueprints/{BP}/print_providers/{PP}/variants.json")["variants"]
    sizes = {}
    for v in vs:
        sizes.setdefault(v["options"]["color"], set()).add(v["options"]["size"])
    ok = {c for c, got in sizes.items() if set(SIZES) <= got}
    return {v["id"]: v["options"]["color"] for v in vs if v["options"]["size"] == SIZE and v["options"]["color"] in COLOURS and v["options"]["color"] in ok}


def swatch(im: Image.Image, box) -> str:
    x0, y0, x1, y1 = box
    cx, cy, rx, ry = (x0 + x1) // 2, (y0 + y1) // 2, (x1 - x0) // 8, (y1 - y0) // 8
    px = sorted(im.crop((cx - rx, cy - ry, cx + rx, cy + ry)).getdata(), key=sum)
    return "#%02x%02x%02x" % px[len(px) // 2]


def main():
    pick = in_stock()
    out = ROOT / "web/hoodies"
    out.mkdir(parents=True, exist_ok=True)
    area_file = out / "area.json"
    area = json.loads(area_file.read_text()) if area_file.exists() else None
    file = lambda c: out / (c.lower().replace(" ", "_") + ".jpg")
    todo = {v: c for v, c in pick.items() if not file(c).exists()}
    dot = upload(Image.new("RGBA", (200, 200), (128, 128, 128, 255)), "temp_dot.png") if todo else None
    made = []
    try:
        batch = list(todo.items())
        for i in range(0, len(batch), 8):
            part = dict(batch[i:i + 8])
            made.append(draft("TEMP blank hoodie (delete)", "back", dot, list(part), 0.05))
            for c, im in fronts(made[-1], part).items():
                im.save(file(c), quality=88)
        if area is None:
            solid = upload(Image.new("RGBA", (2919, 1944), (255, 0, 255, 255)), "temp_front_area.png")
            made.append(draft("TEMP front area (delete)", "front", solid, [next(v for v, c in pick.items() if c == "White")], 1))
            white = fronts(made[-1], {v: c for v, c in pick.items() if c == "White"})["White"]
            diff = ImageChops.difference(white, Image.open(file("White")).convert("RGB")).convert("L").point(lambda v: 255 if v > 60 else 0)
            box = diff.getbbox()
            w, h = white.size
            area = {"photo": [w, h], "box": box, "frac": [box[0] / w, box[1] / h, (box[2] - box[0]) / w, (box[3] - box[1]) / h]}
    finally:
        for pid in made:
            api(f"shops/{SHOP}/products/{pid}.json", "DELETE")
        print("deleted", made)
    names = sorted(pick.values())
    area["colours"] = {c: swatch(Image.open(file(c)).convert("RGB"), area["box"]) for c in names}
    area_file.write_text(json.dumps(area, indent=1))
    print(len(names), "colours in stock in every size")


if __name__ == "__main__":
    main()
