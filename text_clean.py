# -*- coding: utf-8 -*-
"""تنضيف مقدمات السكرابر والتكرار في أول النص، وبوابة تمنع النشر لو باقي تكرار.
- يشيل: «متابعة/تابع/عاجل/عاجل جدا/بث مباشر/فيديو/صور/تفاصيل/ننشر/اقرأ أيضا» من أول التفاصيل.
- يشيل أي كلمة أو عبارة (١–٣ كلمات) مكررة ورا بعضها في أول ٦٠ حرف.
- بوابة: أي كلمة ٣ مرات ورا بعضها، أو نفس العبارة مرتين في أول ٦٠ حرف → النشر يتوقف.
"""
import re

INTROS = ['متابعة', 'تابع', 'عاجل جدا', 'عاجل', 'بث مباشر', 'فيديو', 'صور', 'تفاصيل', 'ننشر',
          'اقرأ أيضا', 'إقرأ أيضا', 'اقرا ايضا', 'إقرأ أيضاً', 'اقرأ أيضاً']
SEP = re.compile(r'^[\s:،,\-–—|•]+')


def _strip_intros(t):
    changed = True
    out = (t or '').strip()
    while changed:
        changed = False
        for w in INTROS:
            if out.startswith(w):
                rest = out[len(w):]
                if rest[:1] in (':', '،', ',', '-', '|', ' ', '\u00a0'):
                    out = SEP.sub('', rest).strip()
                    changed = True
                    break
    return out


def _collapse(t):
    """شيل تكرار كلمة أو عبارة (١–٣ كلمات) ورا بعضها في أول النص."""
    words = (t or '').split()
    if not words:
        return t or ''
    head_n = 0
    for w in words:
        head_n += len(w) + 1
        if head_n > 90:
            break
    changed = True
    while changed:
        changed = False
        n = len(words)
        for size in (3, 2, 1):
            for i in range(0, min(n - size * 2, 12)):
                a = words[i:i + size]
                b = words[i + size:i + size * 2]
                if [x.strip('.,:،') for x in a] == [x.strip('.,:،') for x in b]:
                    del words[i + size:i + size * 2]
                    changed = True
                    break
            if changed:
                break
    return ' '.join(words)


def clean_text(t):
    return _collapse(_strip_intros(t))


def offenders(it):
    """ترجع سبب الرفض لو أول التفاصيل فيها تكرار."""
    for field in ('details', 'summary', 'khulasa', 'dalala'):
        t = (it.get(field) or '').strip()
        if not t:
            continue
        head = ' '.join(t.split()[:12])[:60]
        w = head.split()
        # كلمة ٣ مرات ورا بعضها
        for i in range(len(w) - 2):
            if w[i].strip('.,:،') == w[i + 1].strip('.,:،') == w[i + 2].strip('.,:،'):
                return '%s: كلمة مكررة ٣ مرات — %s' % (field, w[i])
        # نفس العبارة (٢–٣ كلمات) مرتين ورا بعض
        for size in (3, 2):
            for i in range(len(w) - size * 2 + 1):
                a = [x.strip('.,:،') for x in w[i:i + size]]
                b = [x.strip('.,:،') for x in w[i + size:i + size * 2]]
                if a == b:
                    return '%s: عبارة مكررة — %s' % (field, ' '.join(a))
        # مقدمة سكرابر
        for intro in INTROS:
            if t.startswith(intro) and len(t) > len(intro) and t[len(intro)] in ':،, -|':
                return '%s: مقدمة سكرابر — %s' % (field, intro)
    return None


def apply(items):
    fixed, bad = 0, []
    for it in items:
        touched = False
        for field in ('details', 'summary', 'khulasa', 'dalala'):
            v = it.get(field)
            if not v:
                continue
            nv = clean_text(v)
            if nv != v:
                it[field] = nv
                touched = True
        if touched:
            fixed += 1
        why = offenders(it)
        if why:
            bad.append(((it.get('title') or '')[:50], why))
    return fixed, bad


if __name__ == '__main__':
    import json, sys
    p = sys.argv[1] if len(sys.argv) > 1 else 'news.json'
    d = json.load(open(p, encoding='utf-8'))
    n, bad = apply(d['items'])
    json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('text_clean: بنود اتصلحت %d · مخالف باقي %d من %d' % (n, len(bad), len(d['items'])))
    for t, why in bad[:10]:
        print('  -', t, '|', why)
