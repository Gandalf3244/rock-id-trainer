"""Captioned sheet of extra candidates (title + start of description): sheets/cand_<id>.jpg"""
import json, sys, textwrap
from PIL import Image, ImageDraw, ImageFont
f = ImageFont.truetype("arial.ttf", 11); b = ImageFont.truetype("arialbd.ttf", 17)
rej = {tuple(l.rstrip("\n").split("\t")) for l in open("rejected.txt", encoding="utf-8")}
for sid in sys.argv[1:]:
    base = json.load(open(f"cache/{sid}/candidates.json", encoding="utf-8")); ex = json.load(open(f"cache/{sid}/extra.json", encoding="utf-8"))
    it = [(i + len(base), c) for i, c in enumerate(ex) if (sid, c["title"]) not in rej]
    C, W, H, cap = 8, 200, 165, 54; rows = -(-len(it) // C)
    im = Image.new("RGB", (C * W, rows * (H + cap) + 22), (30, 30, 30)); d = ImageDraw.Draw(im); d.text((4, 1), sid, fill=(255, 255, 0), font=b)
    for k, (i, c) in enumerate(it):
        x, y = k % C * W, k // C * (H + cap) + 22
        try:
            q = Image.open(f"cache/{sid}/thumbs/{i:02d}.jpg").convert("RGB"); q.thumbnail((W - 4, H - 2)); im.paste(q, (x + 2, y))
        except Exception: pass
        d.rectangle([x, y, x + 34, y + 19], fill=(0, 0, 0)); d.text((x + 2, y), str(i), fill=(255, 255, 255), font=b)
        d.multiline_text((x + 2, y + H), "\n".join(textwrap.wrap(c["title"][5:], 33)[:2] + textwrap.wrap(c["desc"].replace("\n", " "), 33)[:2]), fill=(200, 220, 255), font=f, spacing=1)
    im.save(f"sheets/cand_{sid}.jpg", quality=82); print(sid, len(it), im.size)
