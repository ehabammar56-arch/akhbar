# -*- coding: utf-8 -*-
"""تنضيف البنود اللي نصها مش محتوى حقيقي:
- drop: نص طويل من عناوين متلزقة أو روابط تنقّل → البند يتشال.
- clear: التفاصيل مجرد نسخة قصيرة من الملخص أو فيها «..» → التفاصيل تتمسح ويعاد بناؤها."""
import re

NAV = ('اختر الشخصية', 'أبرز إنجازات', 'ماذا صنعت العقوبات')

def norm(t):
    return re.sub(r'\s+', ' ', (t or '')).strip()

def _glued(t):
    t = norm(t)
    if len(t) > 250 and t.count('..') >= 2:
        return True
    return any(w in t for w in NAV)


def verdict(it):
    det = norm(it.get('details') or '')
    summ = norm(it.get('summary') or '')
    kh = norm(it.get('khulasa') or '')
    txt = det or summ or kh
    # (٣١/١٢) لو التفاصيل سليمة والزحمة في حقل تاني → نمسح الحقل التاني بدل ما نشيل البند
    if det and not _glued(det) and (_glued(summ) or _glued(kh)):
        return ('clearfield', 'حقل تاني فيه عناوين متلزقة')
    if not txt:
        # بعد إعادة البناء: لو لسه مفيش تفاصيل ولا خلفية → البند ميتنشرش
        if it.get('_repaired'):
            return ('drop', 'مفيش محتوى بعد إعادة البناء')
        return (None, None)
    if len(txt) > 250 and (det.count('..') >= 2 or summ.count('..') >= 2):
        return ('drop', 'نص طويل من عناوين متلزقة')
    for w in NAV:
        if w in txt:
            return ('drop', 'نص روابط تنقّل')
    if det and summ and det == summ and len(det) < 70:
        return ('clear', 'تفاصيل = ملخص ومفيها <70 حرف')
    if det and det.count('..') >= 2:
        return ('clear', 'تفاصيل فيها «..»')
    if det and kh and det == kh and len(det) < 70:
        return ('clear', 'تفاصيل = نفهم إيه ومفيها <70 حرف')
    return (None, None)

def apply(items):
    keep, dropped, cleared = [], [], []
    for it in items:
        v, why = verdict(it)
        if v == 'drop':
            dropped.append(((it.get('title') or '')[:55], why))
            continue
        if v == 'clearfield':
            for f in ('summary', 'khulasa', 'dalala'):
                if _glued(it.get(f)):
                    it[f] = ''
            cleared.append(((it.get('title') or '')[:55], why))
            keep.append(it)
            continue
        if v == 'clear':
            if it.get('_repaired') and not (it.get('background') or '').strip():
                dropped.append(((it.get('title') or '')[:55], 'تفاصيل مكسورة ومفيش خلفية'))
                continue
            it['details'] = ''
            cleared.append(((it.get('title') or '')[:55], why))
        keep.append(it)
    items[:] = keep
    return dropped, cleared
