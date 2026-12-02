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
COLOURS = ["Black", "Charcoal", "Dark Chocolate", "Forest Green", "Heliconia", "Light Blue", "Light Pink", "Maroon",
           "Military Green", "Mint Green", "Navy", "Orchid", "Purple", "Sand", "Sport Grey", "White"]
SIZE = "M"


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
        if len(got) == len(names):
            return {c: Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})).read())).convert("RGB") for c, u in got.items()}
        time.sleep(5)
    raise SystemExit("mockups never showed up")


def main():
    vs = api(f"catalog/blueprints/{BP}/print_providers/{PP}/variants.json")["variants"]
    pick = {v["id"]: v["options"]["color"] for v in vs if v["options"]["size"] == SIZE and v["options"]["color"] in COLOURS}
    dot = upload(Image.new("RGBA", (200, 200), (128, 128, 128, 255)), "temp_dot.png")
    solid = upload(Image.new("RGBA", (2919, 1944), (255, 0, 255, 255)), "temp_front_area.png")
    made = []
    try:
        made.append(draft("TEMP blank hoodie (delete)", "back", dot, list(pick), 0.05))
        made.append(draft("TEMP front area (delete)", "front", solid, [next(v for v, c in pick.items() if c == "White")], 1))
        out = ROOT / "web/hoodies"
        out.mkdir(parents=True, exist_ok=True)
        blank = fronts(made[0], pick)
        for c, im in blank.items():
            im.save(out / (c.lower().replace(" ", "_") + ".jpg"), quality=88)
        white = fronts(made[1], {v: c for v, c in pick.items() if c == "White"})["White"]
        diff = ImageChops.difference(white, blank["White"]).convert("L").point(lambda v: 255 if v > 60 else 0)
        box = diff.getbbox()
        w, h = white.size
        area = {"photo": [w, h], "box": box, "frac": [box[0] / w, box[1] / h, (box[2] - box[0]) / w, (box[3] - box[1]) / h]}
        (out / "area.json").write_text(json.dumps({"colours": COLOURS, **area}, indent=1))
        print("front area on the photo:", area)
    finally:
        for pid in made:
            api(f"shops/{SHOP}/products/{pid}.json", "DELETE")
        print("deleted", made)


if __name__ == "__main__":
    main()
