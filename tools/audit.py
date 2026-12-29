"""Flag published photos whose Commons title/description disagrees with the label. Writes cache/flags.txt."""
import json, re
from pathlib import Path
R = Path(__file__).resolve().parent
js = (R.parent / "js/data.js").read_text(encoding="utf-8")
live = json.loads(js[js.index("["):js.rindex("]") + 1])
sp = {s["id"]: s for s in json.loads((R / "specimens.json").read_text(encoding="utf-8"))}
meta = json.loads((R / "cache/meta.json").read_text(encoding="utf-8"))
def terms(s):
    out = {w.lower() for w in s["q"] + [s["name"]] + s.get("accept", [])}
    return {re.sub(r"\s*\(.*?\)", "", p).strip() for w in out for p in w.split("/")} - {""}
T = {i: terms(s) for i, s in sp.items()}
has = lambda t, x: re.search(r"(?<![a-z])" + re.escape(t) + r"(?![a-z]{3,})", x)
out = []; n = 0
for s in live:
    rows = []
    for k, p in enumerate(s["photos"]):
        m = meta["File:" + p["t"]]
        ti = p["t"].lower().replace("_", " "); tx = ti + " " + m["desc"].lower()
        why = []
        if not any(has(t, ti) for t in T[s["id"]]):
            why.append("NONAME" if not any(has(t, tx) for t in T[s["id"]]) else "desc-only")
        oth = [o for o in T if o != s["id"] and any(has(t, ti) for t in T[o] - T[s["id"]] if not any(t in q for q in T[s["id"]]))]
        if oth: why.append("ALSO:" + ",".join(oth))
        if why: rows.append(f"  {k} [{' '.join(why)}] {p['t'][:110]} || {m['desc'][:170]} || {'; '.join(m['cats'][:3])[:90]}"); n += 1
    if rows: out.append(f"## {s['id']} ({len(s['photos'])})"); out += rows
(R / "cache/flags.txt").write_text("\n".join(out), encoding="utf-8")
print(n, "flagged", (R / "cache/flags.txt").stat().st_size)
