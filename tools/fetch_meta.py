"""Fetch the full Commons description and categories of every published photo -> cache/meta.json."""
import json, re, html
from crawl import api, ROOT
js = (ROOT.parent / "js/data.js").read_text(encoding="utf-8")
specs = json.loads(js[js.index("["):js.rindex("]") + 1])
f = ROOT / "cache/meta.json"
meta = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
titles = sorted({"File:" + p["t"] for s in specs for p in s["photos"]} - set(meta))
for i in range(0, len(titles), 40):
    chunk, cont = titles[i:i + 40], {}
    while True:
        d = api({"action": "query", "titles": "|".join(chunk), "prop": "imageinfo|categories",
                 "iiprop": "extmetadata", "iiextmetadatafilter": "ImageDescription|ObjectName",
                 "cllimit": "max", "clshow": "!hidden", **cont})
        norm = {n["to"]: n["from"] for n in d.get("query", {}).get("normalized", [])}
        for p in d.get("query", {}).get("pages", []):
            t = norm.get(p["title"], p["title"])
            m = meta.setdefault(t, {"desc": "", "cats": []})
            if p.get("missing"): m["missing"] = True
            for ii in p.get("imageinfo", []):
                v = ii.get("extmetadata", {}).get("ImageDescription", {}).get("value", "")
                m["desc"] = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(v))).strip()
            m["cats"] += [c["title"][9:] for c in p.get("categories", [])]
        cont = d.get("continue")
        if not cont: break
    print(i + len(chunk), "/", len(titles), flush=True)
f.write_text(json.dumps(meta, ensure_ascii=False, indent=0), encoding="utf-8")
print("missing:", [t for t, m in meta.items() if m.get("missing")], "no desc:", sum(not m["desc"] for m in meta.values()))
