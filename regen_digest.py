# -*- coding: utf-8 -*-
"""يعيد بناء highlights.json و digest.json لكل تاب، ويحدّث خريطة digest في news.json بدون سحب أخبار جديدة."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.chdir(HERE)
import update

hl = update.update_highlights()
dg = update.build_digest()

d = json.load(open('digest.json', encoding='utf-8'))
per = {}
for tab, lst in (d.get('by_tab') or {}).items():
    if lst:
        per[tab] = lst[0]
p = json.load(open('news.json', encoding='utf-8'))
p['digest'] = per
json.dump(p, open('news.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

h = json.load(open('highlights.json', encoding='utf-8'))
print('highlights', hl, 'digest', dg)
for tab, lst in (h.get('by_tab') or {}).items():
    print('  %-8s %2d | days: %s' % (tab, len(lst), ','.join(sorted({(x.get('day') or '')[-5:] for x in lst}))))
print('digest per tab:', {k: len(v) for k, v in (d.get('by_tab') or {}).items()})
