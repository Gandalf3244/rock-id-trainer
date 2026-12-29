"""Remove wrong photos from picks.txt and remember them in rejected.txt.

Usage: python reject.py < lines like "beryl 7 12"   (indices into the published js/data.js photo list)
"""
import json, re, sys, os
js = open('../js/data.js', encoding='utf-8').read()
live = {s['id']: s for s in json.loads(js[js.index('['):js.rindex(']') + 1])}
picks, order = {}, []
for l in open('picks.txt', encoding='utf-8'):
    m = re.match(r'^(\w+):\s*(.*)', l)
    if m:
        if m.group(1) not in picks: order.append(m.group(1))
        picks[m.group(1)] = [int(x) for x in m.group(2).split()]
log = open('rejected.txt', 'a', encoding='utf-8'); n = 0
for line in sys.stdin:
    sid, *ks = line.split() or ['']
    if not sid: continue
    c = json.load(open(f'cache/{sid}/candidates.json', encoding='utf-8'))
    if os.path.exists(f'cache/{sid}/extra.json'): c += json.load(open(f'cache/{sid}/extra.json', encoding='utf-8'))
    bad = {'File:' + live[sid]['photos'][int(k)]['t'] for k in ks}
    keep = [i for i in picks[sid] if c[i]['title'] not in bad]
    gone = len(picks[sid]) - len(keep); n += gone
    if gone != len(ks): print('MISMATCH', sid, gone, len(ks))
    picks[sid] = keep
    for t in sorted(bad): log.write(f'{sid}\t{t}\n')
    print(sid, len(keep), end=' | ' if len(keep) >= 10 else ' <10 | ')
open('picks.txt', 'w', encoding='utf-8').write('# specimen: chosen candidate indices\n' + ''.join(f"{k}: {' '.join(map(str, picks[k]))}\n" for k in order))
print('\nrejected', n)
