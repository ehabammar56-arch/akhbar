# -*- coding: utf-8 -*-
"""يملّي «التفاصيل» من نص صفحة الخبر اللي اتجاب بـweb_fetch.
المدخل: ملف JSON فيه [{url,text}] — مفيش نص مكتوب بالإيد هنا.
بيختار أول ٢–٤ جمل فيها أرقام أو أسماء من متن الخبر، وبيسيب مصدرها."""
import json, re, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import classify as cl

BAD = re.compile(r'(اقرأ|شاهد|تابعنا|اشترك|جميع الحقوق|©|الوسوم|موضوعات|قد يعجبك|الأكثر قراءة|إعلان|'
                 r'^\[|^\||https?://|^#|^\*|المصدر:|^بوابة|^جريدة)')
AR = re.compile(r'[\u0600-\u06FF]')


def sentences(txt):
    out = []
    for line in (txt or '').split('\n'):
        line = line.strip()
        if not line or len(line) < 40:
            continue
        if line.startswith('#') or line.startswith('![') or BAD.search(line):
            continue
        if len(AR.findall(line)) < len(line) * 0.4:
            continue
        for s in re.split(r'(?<=[.!؟])\s+', line):
            s = s.strip()
            if 45 <= len(s) <= 400 and not BAD.search(s):
                out.append(s)
    return out


def pick(txt, title):
    ss = sentences(txt)
    picked, seen = [], set()
    for s in ss:
        if cl.similar(s, title) >= 0.7:
            continue
        k = s[:40]
        if k in seen:
            continue
        seen.add(k)
        picked.append(s)
        if sum(len(x) for x in picked) > 520:
            break
        if len(picked) >= 4:
            break
    return ' '.join(picked).strip()


def main(path):
    rows = json.load(open(path, encoding='utf-8'))
    d = json.load(open(os.path.join(HERE, 'news.json'), encoding='utf-8'))
    items = d['items']
    filled = []
    for r in rows:
        txt = r.get('text') or ''
        if len(txt) < 200:
            continue
        url = r.get('url') or ''
        best, bs = None, 0.0
        for it in items:
            if it.get('details'):
                continue
            sc = cl.similar(txt[:400], it.get('title') or '')
            if sc > bs:
                bs, best = sc, it
        if not best or bs < 0.5:
            continue
        body = pick(txt, best.get('title') or '')
        if len(body) < 90:
            continue
        best['details'] = body
        best['details_source'] = best.get('source') or ''
        filled.append(((best.get('title') or '')[:55], len(body), round(bs, 2)))
    json.dump(d, open(os.path.join(HERE, 'news.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('fill_from_fetch: filled %d' % len(filled))
    for t, n, s in filled:
        print('  + %s (%d chars, sim %.2f)' % (t, n, s))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '/tmp/f1.json')
