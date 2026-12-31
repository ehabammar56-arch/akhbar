# -*- coding: utf-8 -*-
"""توليد «نفهم إيه» و«الدلالة ليك» لأي خبر لسه من غير شرح — من نص الخبر نفسه بس، من غير أي أرقام مخترعة."""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)

JUNK = [
    r'حفظ\s*شارِ?كْ[^.]*\.?', r'شارِ?كْ[^.]*\.?', r'وقت القراءة\s*:?\s*\d*\s*دقائق?\.?',
    r'اقرأ\s*(أيضًا|ايضا|كمان)[^.]*\.?', r'تابعنا[^.]*\.?', r'اشترك[^.]*\.?',
    r'(?i:read more).*', r'(?i:share).*', r'https?://\S+', r'#\S+', r'المصدر\s*:[^.]*\.?',
    r'\(\s*صورة\s*:[^)]*\)', r'صورة\s*:[^.]*\.',
    r'تصوير\s*:\s*\S+(?:\s+\S+)?', r'صورة\s*أرشيفية[^.]*\.?', r'\bA\s*A\b',
    r'^(?:كتب|بقلم|وكالات|متابعات|خاص)\s*[-:،]?\s*',
    r'\b\d{1,2}\s+(?:يناير|فبراير|مارس|أبريل|ابريل|مايو|يونيو|يوليو|أغسطس|اغسطس|سبتمبر|أكتوبر|اكتوبر|نوفمبر|ديسمبر)\s+\d{4}\b',
]

DALALA = {
    'egypt': 'خبر مصري؛ المتابعة هنا لمتابعة أثره على الأسعار والخدمات في مصر.',
    'world': 'خبر خارجي؛ تأثيره بيوصل لمصر عبر الأسعار والطاقة والاستيراد.',
    'markets': 'خبر أسواق؛ الأسعار في التاب بتتحدث لوحدها مع كل قراءة.',
    'stocks': 'خبر بورصة مصرية؛ الأرقام في كروت المؤشرات فوق محدثة.',
    'global': 'خبر بورصة عالمية؛ بيأثر على شهية المخاطرة والأسواق الناشئة.',
    'sport': 'خبر رياضي؛ مالوش أثر اقتصادي.',
    'weather': 'خبر طقس؛ بيفرق في التنقل والزراعة والكهرباء.',
    'info': 'معلومة عامة؛ مصدرها مكتوب جنبها.',
    'books': 'دليل قراءة؛ مالوش أثر اقتصادي.',
}


JUNK_HIT = re.compile('|'.join(JUNK))
NAV_RE = re.compile(r'أقسام رئيسية|أخبار اقتصاد صحة وعلوم|رياضة تحقيقات|الأكثر قراءة|اقرأ (أيضًا|ايضا|أيضا)')


STOP = set('في من على عن الى إلى مع بعد قبل بين أن ان إن هذا هذه التي الذي كما قد لا ما و او أو the of in to and a an for on at is as by with'.split())


def _cw(t):
    t = re.sub(r'[\u064B-\u0652\u0670\u0640]', '', str(t or ''))
    t = re.sub(r'[^\u0621-\u064Aa-zA-Z0-9 ]+', ' ', t)
    return [w for w in t.split() if len(w) > 1 and w not in STOP]


def adds_info(cand, title, min_extra=2, min_words=6):
    cw = _cw(cand)
    if len(cw) < min_words:
        return False
    tw = set(_cw(title))
    extra = [w for w in cw if w not in tw]
    return len(extra) >= min_extra


def clean(s):
    s = re.sub(r'\s+', ' ', str(s or '')).strip()
    for p in JUNK:
        s = re.sub(p, ' ', s)
    s = re.sub(r'\s+', ' ', s).strip(' .،-|')
    return s


def first_sentences(s, limit=200):
    out = ''
    parts = [p for p in re.split(r'(?<=[.!؟])\s+', s) if p.strip()]
    parts = [p for p in parts if len(p.split()) >= 6] or parts
    for part in parts:
        if len(out) + len(part) > limit and out:
            break
        out = (out + ' ' + part).strip()
        if len(out) >= limit * 0.6:
            break
    return out or s[:limit].strip()


def cut_title_prefix(title, summ):
    """شيل أي بداية مكررة من العنوان (نصوص RSS بتبدأ بجزء من العنوان مقطوع)."""
    tw = clean(title).split()
    sw = summ.split()
    if not tw or not sw:
        return summ
    tset = set(tw)
    i = 0
    while i < len(sw) and i < 14:
        w = sw[i].strip('.,،«»"\'')
        hit = w in tset or any(t.endswith(w) and len(w) > 2 for t in tset)
        if not hit:
            break
        i += 1
    rest = ' '.join(sw[i:]).strip()
    return rest if len(rest.split()) >= 5 else summ


def build_khulasa(it):
    # (٣١/١٢ — طلب الأب) «نفهم إيه» = شرح المصطلح/الميكانيزم، مش نسخة من ملخص الخبر.
    try:
        import terms as _tm
        _mech = _tm.explain(it.get('title'), it.get('summary'), it.get('details'))
        if _mech:
            return _mech
    except Exception:
        pass
    title = clean(it.get('title'))
    summ = clean(it.get('summary'))
    src = it.get('source') or 'المصدر'
    if summ and summ != title:
        line = first_sentences(cut_title_prefix(title, summ), 220)
        if line and adds_info(line, title):
            return line
        # محاولة تانية: الجمل المتصلة بالعنوان بس (بعد ما اتشالت قوايم/تعليقات)
        tw = set(_cw(title))
        tied = [q.strip() for q in re.split(r'(?<=[.!؟])\s+|\n+', summ)
                if len(q.strip().split()) >= 6 and (set(_cw(q)) & tw)]
        if tied:
            cand = ' '.join(tied[:2])[:220].strip()
            if cand and adds_info(cand, title):
                return cand
    k = clean(it.get('khulasa'))
    if k and adds_info(k, title):
        return k
    # مفيش شرح حقيقي — منكتبش الاحتياطي هنا. update.py بيأجّل الكارت ٣ ساعات وبعدها بيحط الاحتياطي.
    return None


DALALA_KEYS = ("سعر", "أسعار", "تكلفة", "جنيه", "دولار", "فائدة", "تضخم", "رسوم", "دعم", "قرار",
               "مواطن", "مستثمر", "سوق", "شركات", "مصانع", "إنتاج", "تصدير", "استيراد", "وظائف",
               "مستهلك", "بنزين", "كهرباء", "إيجار", "شحن", "تأمين", "ضرائب", "جمارك", "معاش",
               "أجور", "ميزانية", "عجز", "احتياطي", "سيولة", "مؤشر", "أسهم", "تداول", "عائد")


def build_dalala(it):
    """«الدلالة ليك» من نص الخبر نفسه: جملة أثر من الفقرة التانية/التالتة (مش الأولى)،
    أو من بند أرقام مربوط بنفس الرقم. مفيش → None (البوابة بتحط قالب وتعدّه)."""
    title = it.get('title') or ''
    kh = clean(it.get('khulasa') or '')
    sents = []
    for src in (it.get('summary'), it.get('khulasa')):
        if not src:
            continue
        for q in re.split(r'(?<=[.!؟])\s+|\n+', str(src)):
            q = clean(q)
            if len(q.split()) >= 6 and len(q) <= 220:
                sents.append(q)
    seen = set()
    tw = set(_cw(title))
    kw = set(_cw(kh))
    scored = []
    for pos, q in enumerate(sents):
        if q in seen or q.startswith('التفاصيل في المصدر'):
            continue
        seen.add(q)
        if kh and (q in kh or kh in q):
            continue
        qw = set(_cw(q))
        if not ((tw & qw) or (kw & qw)):
            continue
        hits = sum(1 for k in DALALA_KEYS if k in q)
        has_num = bool(re.search(r'\d', q))
        if not hits and not has_num:
            continue
        # الجملة الأولى غالبًا تفاصيل الحدث: نفضّلها الأخيرة في الترتيب
        score = hits * 2 + (2 if has_num else 0) + (2 if pos > 0 else 0) + (1 if (tw & qw) else 0)
        scored.append((score, -pos, q))
    if not scored:
        return None
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return scored[0][2]


def main():
    p = 'news.json'
    d = json.load(open(p, encoding='utf-8'))
    items = d.get('items') or []
    added_k = added_d = added_s = 0
    unresolved = 0
    templ = set(DALALA.values())
    dropped_summ = 0
    for it in items:
        if NAV_RE.search(it.get('summary') or ''):
            it['summary'] = ''
            dropped_summ += 1
        auto = it.get('dalala') in templ
        if auto and it.get('khulasa'):
            it['khulasa'] = ''
        cur = it.get('khulasa')
        if cur and not cur.startswith('التفاصيل في المصدر') and not adds_info(cur, it.get('title') or ''):
            it['khulasa'] = ''
        if cur and JUNK_HIT.search(cur):
            it['khulasa'] = ''      # تعليق صورة/حقوق اتسرب كشرح — يتشال ويتولّد من جديد
        if not it.get('khulasa'):
            k = build_khulasa(it)
            if k:
                it['khulasa'] = k
                added_k += 1
            else:
                unresolved += 1
        if not it.get('dalala'):
            it['dalala'] = DALALA.get(it.get('tab'), DALALA['world'])
            added_d += 1
        if not clean(it.get('summary')) and it.get('khulasa'):
            it['summary'] = it['khulasa']
            added_s += 1
    if added_k or added_d or added_s or dropped_summ:
        json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    left = sum(1 for i in items if not (i.get('khulasa') and i.get('dalala')))
    print('explain_auto: khulasa +%d | dalala +%d | summary +%d | nav-dropped %d | no-real-explain %d | still missing %d' % (added_k, added_d, added_s, dropped_summ, unresolved, left))


if __name__ == '__main__':
    main()
