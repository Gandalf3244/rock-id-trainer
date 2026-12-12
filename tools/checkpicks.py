"""Report picks problems: counts under 10, files picked for 2+ specimens, and titles naming another specimen."""
import json, re, os, collections
sp = json.load(open('specimens.json', encoding='utf-8'))
picks = {}
for l in open('picks.txt', encoding='utf-8'):
    m = re.match(r'^(\w+):\s*(.*)', l)
    if m: picks[m.group(1)] = [int(x) for x in m.group(2).split()]
owner = collections.defaultdict(list)
for s in sp:
    sid = s['id']
    c = json.load(open(f'cache/{sid}/candidates.json', encoding='utf-8')) if os.path.exists(f'cache/{sid}/candidates.json') else []
    if os.path.exists(f'cache/{sid}/extra.json'):
        c += json.load(open(f'cache/{sid}/extra.json', encoding='utf-8'))
    idx = picks.get(sid, [])
    bad = [i for i in idx if i >= len(c)]
    if bad: print('OUT OF RANGE', sid, bad)
    for i in idx:
        if i < len(c): owner[c[i]['title']].append(sid)
    if len(idx) < 10: print('UNDER 10', sid, len(idx))
for t, ss in owner.items():
    if len(set(ss)) > 1: print('SHARED', sorted(set(ss)), t[:90])
print('total', sum(len(v) for v in picks.values()), 'specimens with picks', len(picks), 'of', len(sp))
