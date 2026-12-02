"""Real Printify mockups for one design, to check the site preview against what Printify shows.

  python3 tools/real_mockup.py 8-11-b3-s2B Royal out_prefix

Uploads the print files from render.py, makes one throwaway unpublished draft for that hoodie colour, saves every mockup
camera as out_prefix_<camera>.jpg, deletes the draft."""

import io
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mockups import SHOP, BP, PP, api, upload, in_stock
import render


def main():
    code, colour, prefix = sys.argv[1], sys.argv[2], sys.argv[3]
    look = render.decode(code)
    variant = next(v for v, c in in_stock().items() if c == colour)
    placeholders = [{"position": pos, "images": [{"id": upload(img, f"check_{pos}.png"), "x": 0.5, "y": 0.5, "scale": 1, "angle": 0}]}
                    for pos, img in render.prints(look).items()]
    pid = api(f"shops/{SHOP}/products.json", "POST", {
        "title": "throwaway check " + code, "description": "temporary, deleted by tools/real_mockup.py", "blueprint_id": BP,
        "print_provider_id": PP, "variants": [{"id": variant, "price": 9999, "is_enabled": True}],
        "print_areas": [{"variant_ids": [variant], "placeholders": placeholders}]})["id"]
    try:
        for _ in range(30):
            ims = [im for im in api(f"shops/{SHOP}/products/{pid}.json")["images"] if variant in im["variant_ids"]]
            if ims:
                break
            time.sleep(5)
        for im in ims:
            cam = im["src"].split("camera_label=")[-1]
            data = urllib.request.urlopen(urllib.request.Request(im["src"], headers={"User-Agent": "Mozilla/5.0"})).read()
            Path(f"{prefix}_{cam}.jpg").write_bytes(data)
            print(cam)
    finally:
        api(f"shops/{SHOP}/products/{pid}.json", "DELETE")


if __name__ == "__main__":
    main()
