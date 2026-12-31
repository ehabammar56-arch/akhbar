# -*- coding: utf-8 -*-
"""فحص التكرار بين «التفاصيل» و«نفهم إيه» و«الدلالة ليك».
ممنوع: جملة متطابقة (بعد التطبيع) أو تشابه ≥٧٠٪ بين أي جملة في التفاصيل وأي جملة في الحقل التاني."""
import json, re, sys

DIAC = re.compile(r'[\u064B-\u0652\u0670\u0640]')
PUNCT = re.compile(r'[^\w\s\u0600-\u06FF]')

def norm(t):
    t = DIAC.sub('', t or '')
    t = re.sub(r'[\u0623\u0625\u0622]', 'ا', t).replace('\u0649', 'ي').replace('\u0629', 'ه')
    t = PUNCT.sub(' ', t)
    return re.sub(r'\s+', ' ', t).strip()

STOP = set('من في على عن الى إلى مع هذا هذه ذلك التي الذي اللي كان كانت هو هي ما لا لم لن قد كل بعض بين بعد قبل كما ان أن او أو ثم حتى لكن'.split())

def toks(s):
    return {w for w in norm(s).split() if len(w) > 2 and w not in STOP}

def jac(a, b):
    A, B = toks(a), toks(b)
    if not A or not B: return 0.0
    return len(A & B) / len(A | B)

def sents(t):
    parts = re.split(r'(?<=[.!؟])\s+|\n+', (t or '').strip())
    return [p.strip() for p in parts if len(p.strip()) > 12]

def share(a, b):
    """نسبة الكلمات المشتركة (بعد شيل الوقف) من أصغر الحقلين — مقياس الأب."""
    A, B = toks(a), toks(b)
    if not A or not B:
        return 0.0
    return len(A & B) / min(len(A), len(B))


def grams(t, n=5):
    w = norm(t).split()
    return set(tuple(w[i:i + n]) for i in range(max(0, len(w) - n + 1)))


def pair_score(a, b):
    """أقصى تشابه بين أي جملة من a وأي جملة من b، مع كشف التطابق الحرفي.
    (٣١/١٢ — طلب الأب) الحد ٣٥٪ كلمات مشتركة أو مقطع ٥ كلمات متتالية متطابق."""
    best, why = 0.0, ''
    g = grams(a) & grams(b)
    if g:
        return 1.0, 'مقطع ٥ كلمات متطابق: ' + ' '.join(next(iter(g)))
    sa, sb = sents(a), sents(b)
    for x in sa:
        nx = norm(x)
        for y in sb:
            ny = norm(y)
            if nx and nx == ny:
                return 1.0, 'جملة متطابقة: ' + x[:50]
            j = jac(x, y)
            if j > best:
                best, why = j, 'تشابه %.0f%% — %s ⟷ %s' % (j * 100, x[:35], y[:35])
    # تشابه عام بين الحقلين
    sh = share(a, b)
    if sh > best:
        best, why = sh, 'كلمات مشتركة %.0f%% بين الحقلين' % (sh * 100)
    return best, why

def check_item(it, limit=0.35):
    det = it.get('details') or ''
    out = []
    for field, label in (('khulasa', 'نفهم إيه'), ('dalala', 'الدلالة ليك')):
        val = it.get(field) or ''
        if not det or not val:
            continue
        sc, why = pair_score(det, val)
        if sc >= limit:
            out.append({'field': field, 'label': label, 'score': round(sc, 2), 'why': why})
    return out

def audit(path='news.json', limit=0.35, verbose=True):
    d = json.load(open(path, encoding='utf-8'))
    items = d.get('items') or []
    bad = []
    worst = 0.0
    for it in items:
        v = check_item(it, limit)
        if v:
            bad.append((it.get('title', '')[:60], v))
            worst = max(worst, max(x['score'] for x in v))
    if verbose:
        print('tri_gate: بنود مخالفة %d من %d · أقصى تشابه %.0f%%' % (len(bad), len(items), worst * 100), flush=True)
        for t, v in bad[:3]:
            print('  - %s → %s' % (t, v[0]['why'][:110]), flush=True)
    return bad, worst

if __name__ == '__main__':
    audit(sys.argv[1] if len(sys.argv) > 1 else 'news.json')
