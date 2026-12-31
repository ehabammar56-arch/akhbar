# -*- coding: utf-8 -*-
"""إصلاح آلي للتكرار: أي جملة في «نفهم إيه»/«الدلالة ليك» بتتطابق مع جملة في «التفاصيل»
تتشال من الحقل. لو الحقل كله اتشال، الحقل يفضل فاضي (البلوك مش بيظهر) — والبوابة تمنع لو باقي تكرار.
"""
import re
import tri_gate as tg


def _sent_list(t):
    parts = re.split(r'(?<=[.!؟])\s+|\n+', (t or '').strip())
    return [p.strip() for p in parts if p.strip()]


def repair_item(it):
    det = it.get('details') or ''
    if not det:
        return []
    fixed = []
    for field in ('khulasa', 'dalala'):
        val = it.get(field) or ''
        if not val:
            continue
        keep = []
        for s in _sent_list(val):
            if len(s) < 13:
                keep.append(s)
                continue
            sc, why = tg.pair_score(det, s)
            if sc >= 0.7:
                fixed.append((field, s[:50], round(sc, 2)))
            else:
                keep.append(s)
        new = ' '.join(keep).strip()
        # لو الحقل بقى قصير أو لسه فيه تشابه عام، يفضل فاضي بدل ما يتكرر
        if new and tg.pair_score(det, new)[0] < 0.7:
            it[field] = new
        else:
            it[field] = ''
    return fixed


def apply(items):
    n = 0
    for it in items:
        if repair_item(it):
            n += 1
    return n


if __name__ == '__main__':
    import json, sys
    p = sys.argv[1] if len(sys.argv) > 1 else 'news.json'
    d = json.load(open(p, encoding='utf-8'))
    print('tri_repair: بنود اتصلحت', apply(d['items']))
    json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
