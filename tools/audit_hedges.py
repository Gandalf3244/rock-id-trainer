"""List photos whose source hedges about WHAT the specimen is (not just where it is from)."""
import json, re, sys
sys.stdout.reconfigure(encoding="utf-8")
js = open("../js/data.js", encoding="utf-8").read()
L = json.loads(js[js.index("["):js.rindex("]") + 1]); m = json.load(open("cache/meta.json", encoding="utf-8"))
pat = re.compile(r"\"looks\"|looks like|no preserved provenance|not sure|unidentified|labell?ed as|mislabel|misident|suppose|alleged|appears to be|tentativ|uncertain|sold as|\bdyed|heat.treat|synthetic|artificial|replica|\bfake|may be a|might be|could be|probably (a|an|is)\b|possibly (a|an)\b|\(\?\)|\w\?\)|actually", re.I)
for s in L:
    for i, p in enumerate(s["photos"]):
        q = m.get("File:" + p["t"])
        if not q: print("NO META", s["id"], i); continue
        t = p["t"] + " ## " + q.get("desc", "")
        for sen in re.split(r"(?<=[.!])\s+|\n", t):
            if pat.search(sen) and not re.search(r"locality|stratigraphy|Peridot Mesa", sen, re.I):
                print(f"{s['id']} {i}: {sen.strip()[:230]}"); break
