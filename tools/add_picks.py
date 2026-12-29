"""Add candidate numbers to picks.txt. Usage: python add_picks.py < lines like "slate 40 41"  (skips rejected and duplicate photos)"""
import json, os, re, sys
picks = {}
for l in open("picks.txt", encoding="utf-8"):
    m = re.match(r"^(\w+):\s*(.*)", l)
    if m: picks[m.group(1)] = [int(x) for x in m.group(2).split()]
rej = {tuple(l.rstrip("\n").split("\t")) for l in open("rejected.txt", encoding="utf-8")}
for line in sys.stdin:
    sid, *ks = line.split() or [""]
    if not sid: continue
    c = json.load(open(f"cache/{sid}/candidates.json", encoding="utf-8"))
    if os.path.exists(f"cache/{sid}/extra.json"): c += json.load(open(f"cache/{sid}/extra.json", encoding="utf-8"))
    have = {c[i]["title"] for i in picks[sid]}
    for k in map(int, ks):
        t = c[k]["title"]
        if (sid, t) in rej or t in have: print("SKIP", sid, k, t); continue
        picks[sid].append(k); have.add(t)
    print(sid, len(picks[sid]))
open("picks.txt", "w", encoding="utf-8").write("# specimen: chosen candidate indices\n" + "".join(f"{k}: {' '.join(map(str, v))}\n" for k, v in picks.items()))
