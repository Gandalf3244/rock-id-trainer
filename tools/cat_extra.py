"""Extra candidates straight from Commons categories (no search). Usage: python cat_extra.py ID "Category" ["Category" ...]"""
import json, sys
from concurrent.futures import ThreadPoolExecutor
import crawl
sid, cats = sys.argv[1], sys.argv[2:]
cdir = crawl.ROOT / "cache" / sid
base = json.loads((cdir / "candidates.json").read_text(encoding="utf-8"))
seen = {c["title"] for c in base}; found = {}
real = crawl.api
for cat in cats:
    def by_category(p, cat=cat):
        p = {k: v for k, v in p.items() if not k.startswith("gsr")}
        return real({**p, "generator": "categorymembers", "gcmtitle": "Category:" + cat, "gcmtype": "file", "gcmlimit": "100"})
    crawl.api = by_category
    got = crawl.search_info("")
    print(sid, cat, len(got), "new", sum(t not in seen for t in got))
    for t, c in got.items():
        if t not in seen: found.setdefault(t, c)
c = [x for x in found.values() if crawl.ok_file(x)][:48]
for x in c: x.pop("rank", 0); x["score"] = 0; x["sources"] = ["category"]
with ThreadPoolExecutor(2) as ex:
    list(ex.map(lambda ic: crawl.fetch(ic[1]["thumb"], cdir / "thumbs" / f"{ic[0] + len(base):02d}.jpg"), enumerate(c)))
(cdir / "extra.json").write_text(json.dumps(c, indent=1, ensure_ascii=False), encoding="utf-8")
print(sid, "candidates", len(base), "-", len(base) + len(c) - 1)
