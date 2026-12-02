"""Back photos for the site preview, plus where the back and sleeve print areas sit on the front and back photos.

  python3 tools/views.py

Like mockups.py: throwaway unpublished Printify drafts, saves back mockups to web/hoodies/back/, measures the back box and
each sleeve strip (from a two-tone fill, so the strip's top and bottom are known), writes them into web/hoodies/area.json,
deletes every draft."""

import io
import json
import time
import urllib.request

from PIL import Image, ImageChops, ImageFilter

from mockups import ROOT, SHOP, api, upload, draft, in_stock, BP, PP

BACK = (3033, 2528)
SLEEVE = (1181, 4423)
TONES = {"left_sleeve": ((255, 0, 255), (0, 220, 255)), "right_sleeve": ((255, 230, 0), (0, 200, 0))}


def shots(pid: str, names: dict[int, str], label: str) -> dict[str, Image.Image]:
    for i in range(30):
        p = api(f"shops/{SHOP}/products/{pid}.json")
        got = {}
        for im in p["images"]:
            if im["src"].endswith("camera_label=" + label):
                for v in im["variant_ids"]:
                    if v in names and names[v] not in got:
                        got[names[v]] = im["src"]
        if len(got) == len(names) or (got and i >= 8):
            return {c: Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})).read())).convert("RGB") for c, u in got.items()}
        time.sleep(5)
    raise SystemExit("mockups never showed up")


def two_tone(a, b) -> Image.Image:
    im = Image.new("RGBA", SLEEVE, a + (255,))
    im.paste(Image.new("RGBA", (SLEEVE[0], SLEEVE[1] // 2), b + (255,)), (0, SLEEVE[1] // 2))
    return im


def near(px, rgb, tol=70):
    return sum(abs(p - q) for p, q in zip(px, rgb)) < tol * 1.6


def measure(im: Image.Image, blank: Image.Image):
    w, h = im.size
    a, b = im.load(), blank.load()
    out = {}
    for side, (top, bottom) in TONES.items():
        pts = {0: [], 1: []}
        for y in range(0, h, 2):
            for x in range(0, w, 2):
                px = a[x, y]
                if sum(abs(p - q) for p, q in zip(px, b[x, y])) < 60:
                    continue
                for k, rgb in enumerate((top, bottom)):
                    if near(px, rgb):
                        pts[k].append((x, y))
        if not pts[0] or not pts[1]:
            continue
        c = [(sum(p[0] for p in pts[k]) / len(pts[k]), sum(p[1] for p in pts[k]) / len(pts[k])) for k in (0, 1)]
        allp = pts[0] + pts[1]
        out[side] = {"top": [round(v, 1) for v in c[0]], "bottom": [round(v, 1) for v in c[1]],
                     "box": [min(p[0] for p in allp), min(p[1] for p in allp), max(p[0] for p in allp) + 2, max(p[1] for p in allp) + 2],
                     "seen": [len(pts[0]), len(pts[1])]}
        mask = Image.new("L", (w, h), 0)
        mp = mask.load()
        for x, y in allp:
            for dx in (0, 1):
                for dy in (0, 1):
                    mp[x + dx, y + dy] = 255
        out[side]["mask"] = mask
    return out


def close(mask: Image.Image) -> Image.Image:
    return mask.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(7))


def main():
    pick = in_stock()
    out = ROOT / "web/hoodies"
    area_file = out / "area.json"
    area = json.loads(area_file.read_text())
    file = lambda c: out / "back" / (c.lower().replace(" ", "_") + ".jpg")
    white = next(v for v, c in pick.items() if c == "White")
    dot = upload(Image.new("RGBA", (200, 200), (128, 128, 128, 255)), "temp_dot.png")
    made = []
    try:
        batch = [(v, c) for v, c in pick.items() if not file(c).exists()]
        for i in range(0, len(batch), 8):
            part = dict(batch[i:i + 8])
            made.append(draft("TEMP blank hoodie back (delete)", "front", dot, list(part), 0.05))
            for c, im in shots(made[-1], part, "back").items():
                im.save(file(c), quality=88)
        solid = upload(Image.new("RGBA", BACK, (255, 120, 0, 255)), "temp_back_area.png")
        tones = {s: upload(two_tone(*t), f"temp_{s}.png") for s, t in TONES.items()}
        body = {"title": "TEMP back + sleeve areas (delete)", "description": "temporary, deleted by tools/views.py", "blueprint_id": BP,
                "print_provider_id": PP, "variants": [{"id": white, "price": 9999, "is_enabled": True}],
                "print_areas": [{"variant_ids": [white], "placeholders": [
                    {"position": "back", "images": [{"id": solid, "x": 0.5, "y": 0.5, "scale": 1, "angle": 0}]}] + [
                    {"position": s, "images": [{"id": i, "x": 0.5, "y": 0.5, "scale": 1, "angle": 0}]} for s, i in tones.items()]}]}
        made.append(api(f"shops/{SHOP}/products.json", "POST", body)["id"])
        views = {lab: shots(made[-1], {white: "White"}, lab)["White"] for lab in ("front", "back")}
    finally:
        for pid in made:
            api(f"shops/{SHOP}/products/{pid}.json", "DELETE")
        print("deleted", made)
    blanks = {"front": Image.open(out / "white.jpg").convert("RGB"), "back": Image.open(file("White")).convert("RGB")}
    diff = ImageChops.difference(views["back"], blanks["back"]).convert("RGB").load()
    bw, bh = views["back"].size
    vb = views["back"].load()
    xs, ys = [], []
    for y in range(0, bh, 2):
        for x in range(0, bw, 2):
            if sum(diff[x, y]) > 60 and near(vb[x, y], (255, 120, 0)):
                xs.append(x); ys.append(y)
    box = [min(xs), min(ys), max(xs) + 2, max(ys) + 2]
    area["back"] = {"box": box}
    area["sleeves"] = {}
    for lab in ("front", "back"):
        got = measure(views[lab], blanks[lab])
        area["sleeves"][lab] = {}
        for side, m in got.items():
            mask = close(m.pop("mask")).crop(m["box"])
            rgba = Image.new("RGBA", mask.size, (255, 255, 255, 255))
            rgba.putalpha(mask)
            rgba.save(out / f"mask_{lab}_{side}.png")
            area["sleeves"][lab][side] = m
    area["sleeve_px"] = list(SLEEVE)
    area["back_px"] = list(BACK)
    area_file.write_text(json.dumps(area, indent=1))
    print(json.dumps({k: area[k] for k in ("back", "sleeves")})[:1500])


if __name__ == "__main__":
    main()
