"""Captioned review sheets of the published photos: tools/sheets/review_<id>.jpg"""
import json, sys, textwrap
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageDraw, ImageFont
R = Path(__file__).resolve().parent
def go(s):
    C, W, H, cap = 5, 300, 270, 48
    n = len(s["photos"]); rows = -(-n // C)
    im = Image.new("RGB", (C * W, rows * (H + cap) + 26), (30, 30, 30)); d = ImageDraw.Draw(im)
    f = ImageFont.truetype("arial.ttf", 13); b = ImageFont.truetype("arialbd.ttf", 20)
    d.text((6, 2), s["name"], fill=(255, 255, 0), font=b)
    for k, p in enumerate(s["photos"]):
        x, y = k % C * W, k // C * (H + cap) + 26
        q = Image.open(R.parent / "images" / s["id"] / p["f"]); q.draft("RGB", (W * 2, H * 2)); q = q.convert("RGB"); q.thumbnail((W - 4, H - 2))
        im.paste(q, (x + (W - q.width) // 2, y)); d.rectangle([x, y, x + 28, y + 22], fill=(0, 0, 0)); d.text((x + 3, y), str(k), fill=(255, 255, 255), font=b)
        d.multiline_text((x + 3, y + H), "\n".join(textwrap.wrap(p["t"], 43)[:3]), fill=(200, 220, 255), font=f, spacing=1)
    im.save(R / "sheets" / f"review_{s['id']}.jpg", quality=80)
if __name__ == "__main__":
    js = (R.parent / "js/data.js").read_text(encoding="utf-8")
    L = json.loads(js[js.index("["):js.rindex("]") + 1])
    L = [s for s in L if not sys.argv[1:] or s["id"] in sys.argv[1:]]
    with ProcessPoolExecutor(4) as ex: print(len(list(ex.map(go, L))), "sheets")
