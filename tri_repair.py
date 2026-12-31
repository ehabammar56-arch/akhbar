# -*- coding: utf-8 -*-
"""إصلاح آلي للتكرار: أي جملة في «نفهم إيه»/«الدلالة ليك» بتتطابق مع جملة في «التفاصيل»
تتشال من الحقل. لو الحقل كله اتشال، الحقل يفضل فاضي (البلوك مش بيظهر) — والبوابة تمنع لو باقي تكرار.
"""
import re
import tri_gate as tg


def _sent_list(t):
    parts = re.split(r'(?<=[.!؟])\s+|\n+', (t or '').strip())
    return [p.strip() for p in parts if p.strip()]


LIMIT = 0.35
PAIRS = (('details', 'khulasa'), ('details', 'dalala'), ('khulasa', 'dalala'))


def repair_item(it, limit=LIMIT):
    """(٣١/١٢ — طلب الأب) أي طبقتين فيهم تكرار: بنشيل الجمل المكررة من الحقل الأطول،
    ولو الحقل كله مكرر بيتمسح — طبقتين نضيفين أحسن من تلاتة فيهم تكرار."""
    fixed = []
    for A, B in PAIRS:
        a = (it.get(A) or '').strip()
        b = (it.get(B) or '').strip()
        if not a or not b:
            continue
        sc, _why = tg.pair_score(a, b)
        if sc < limit:
            continue
        long_f, short_f = (A, B) if len(a) >= len(b) else (B, A)
        lv = it.get(long_f) or ''
        sv = it.get(short_f) or ''
        keep = []
        for sent in _sent_list(lv):
            if len(sent) < 13:
                keep.append(sent)
                continue
            ssc, _ = tg.pair_score(sent, sv)
            if ssc >= limit:
                fixed.append((long_f, sent[:50], round(ssc, 2)))
            else:
                keep.append(sent)
        new = ' '.join(keep).strip()
        if new and tg.pair_score(new, sv)[0] < limit:
            it[long_f] = new
        else:
            # مفيش حاجة تتبقى من الأطول — بنمسح الأقصر بدل ما نضيّع المحتوى
            it[short_f] = ''
            fixed.append((short_f, '(اتمسح — كله مكرر)', 1.0))
    return fixed


LAST_REMOVED = 0


def apply(items):
    """يرجّع عدد البنود اللي اتصلحت، وبيحفظ في LAST_REMOVED عدد الطبقات المكررة المرفوضة."""
    global LAST_REMOVED
    n = 0
    removed = 0
    for it in items:
        f = repair_item(it)
        if f:
            n += 1
            removed += sum(1 for x in f if 'اتمسح' in x[1])
    LAST_REMOVED = removed
    return n


if __name__ == '__main__':
    import json, sys
    p = sys.argv[1] if len(sys.argv) > 1 else 'news.json'
    d = json.load(open(p, encoding='utf-8'))
    print('tri_repair: بنود اتصلحت', apply(d['items']))
    json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
