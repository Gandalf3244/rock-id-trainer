"""Remove picks whose title contains a substring: python unpick.py SPECIMEN SUBSTRING"""
import json, re, os, sys
sid, sub = sys.argv[1], sys.argv[2]
c = json.load(open(f'cache/{sid}/candidates.json', encoding='utf-8'))
if os.path.exists(f'cache/{sid}/extra.json'):
    c += json.load(open(f'cache/{sid}/extra.json', encoding='utf-8'))
lines = open('picks.txt', encoding='utf-8').read().splitlines()
for k in range(len(lines) - 1, -1, -1):
    m = re.match(rf'^{sid}:\s*(.*)', lines[k])
    if m:
        keep = [i for i in map(int, m.group(1).split()) if sub not in c[i]['title']]
        print(sid, 'removed', len(m.group(1).split()) - len(keep), 'left', len(keep))
        lines[k] = f'{sid}: ' + ' '.join(map(str, keep))
        break
open('picks.txt', 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
