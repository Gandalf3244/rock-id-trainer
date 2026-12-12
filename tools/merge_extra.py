"""Fold a specimen's extra.json into candidates.json so another --extra round numbers after it."""
import json, sys, os
for sid in sys.argv[1:]:
    c = f"cache/{sid}/candidates.json"; e = f"cache/{sid}/extra.json"
    if not os.path.exists(e):
        continue
    base = json.load(open(c, encoding="utf-8")) + json.load(open(e, encoding="utf-8"))
    json.dump(base, open(c, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.remove(e)
    print(sid, len(base))
