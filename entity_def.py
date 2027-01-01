# -*- coding: utf-8 -*-
"""تعريف الكيان من ويكيبيديا العربية — لطبقة «نفهم إيه» لما مفيش مصطلح ولا خلفية في المقال.
كاش في entities.json عشان مفيش نفس الجلب كل دورة."""
import json, os, re, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'entities.json')
UA = 'nabd-news/1.0 (https://ehabammar56-arch.github.io/akhbar/)'


def _load():
    try:
        return json.load(open(CACHE, encoding='utf-8'))
    except Exception:
        return {}


def _save(c):
    try:
        json.dump(c, open(CACHE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass


def _sents(t):
    return [x.strip() for x in re.split(r'(?<=[.!؟])\s+', t or '') if x.strip()]


def get(name, timeout=6):
    """أول جملتين من ملخص ويكيبيديا العربية للكيان — أو '' لو مفيش."""
    name = (name or '').strip()
    if len(name) < 3:
        return ''
    c = _load()
    if name in c:
        return c[name]
    try:
        url = 'https://ar.wikipedia.org/api/rest_v1/page/summary/' + urllib.parse.quote(name)
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read().decode('utf-8'))
        if d.get('type') == 'disambiguation':
            c[name] = ''
            _save(c)
            return ''
        ex = (d.get('extract') or '').strip()
        ss = _sents(ex)[:2]
        out = ' '.join(ss).strip()
        if len(out) < 60 or len(ss) < 1:
            out = ''
        c[name] = out
        _save(c)
        return out
    except Exception:
        return ''
