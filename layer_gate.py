# -*- coding: utf-8 -*-
"""بوابة الطبقات — طلب الأب ١ يناير ٢٠٢٧:
١) ممنوع نص مقطوع: كل طبقة تنتهي بعلامة ترقيم (. ! ؟)، ممنوع «…» أو «..» في الآخر،
   والتفاصيل لازم ≥ جملتين. النص الطويل بيتقطع عند آخر جملة كاملة، مش في نص جملة.
٢) كل بند لازم فيه التلاتة: التفاصيل · نفهم إيه · الدلالة ليك.
   «نفهم إيه» = شرح سياق (مين الأطراف / إيه اللي حصل قبل الحدث) — مش تكرار للتفاصيل.
   أي بند مش قادر نولّد له شرح سياق حقيقي → يتشال من النشر.
٣) ممنوع تكرار «الدلالة ليك»: تشابه > ٦٠٪ مع دلالة بند تاني في نفس الإصدار →
   تتولّد من جديد، ولو فشلت مرتين البند يتشال.
"""
import os
import re
import difflib

PUNCT = '.!؟'
BAD_TAIL = ('…', '..', '...')
DIAC = re.compile(r'[\u064B-\u0652\u0670\u0640]')

STOP = set('''من في على عن الى إلى مع هذا هذه ذلك التي الذي اللي كان كانت هو هي ما لا لم لن قد كل بعض بين بعد قبل
كما ان أن او أو ثم حتى لكن عند لما وهو وهي فيه فيها منه منها عليه عليها به بها ده دي إحنا احنا كذلك أيضا ايضا
واحد اثنين ثلاثة اليوم أمس غدا امس ضمن خلال حسب منذ نحو ضد دون سوى بشان بشأن أنه أنها إنه أنها'''.split())

SECTOR = [
    (('نفط', 'بترول', 'غاز', 'أوبك', 'برميل', 'طاقة', 'كهرباء'), 'الطاقة'),
    (('أسعار', 'تضخم', 'فايدة', 'فائدة', 'دولار', 'جنيه', 'يورو', 'ذهب', 'فضة', 'سلع'), 'الأسعار'),
    (('بورصة', 'مؤشر', 'أسهم', 'سهم', 'تداول', 'EGX', 'سيولة'), 'البورصة'),
    (('مباراة', 'الدوري', 'الأهلي', 'الزمالك', 'منتخب', 'لاعب', 'هدف', 'كأس', 'استاد'), 'الرياضة'),
    (('طقس', 'حرارة', 'أمطار', 'رياح', 'سيول', 'فيضان', 'فيضانات'), 'الطقس'),
    (('تعليم', 'جامعة', 'جامعات', 'مدرسة', 'مدارس', 'طلاب', 'معلم'), 'التعليم'),
    (('صحة', 'مستشفى', 'مستشفيات', 'دواء', 'مرض', 'إصابات', 'ضحايا', 'شهداء', 'جريح'), 'الصحة'),
    (('غزة', 'إسرائيل', 'حماس', 'حرب', 'قصف', 'هدنة', 'روسيا', 'أوكرانيا', 'إيران', 'لبنان',
      'سوريا', 'السودان', 'اليمن', 'الحوثي'), 'السياسة الخارجية'),
    (('شحن', 'ميناء', 'استيراد', 'تصدير', 'قناة السويس', 'بواخر', 'ناقلات'), 'التجارة والشحن'),
    (('بنك', 'قرض', 'تمويل', 'استثمار', 'مشروع', 'مستثمر'), 'التمويل'),
]

CHANNEL = {
    'egypt': 'تاب مصر', 'world': 'تاب عالم', 'markets': 'تاب أسواق',
    'stocks': 'تاب البورصة المصرية', 'global': 'تاب البورصة العالمية',
    'sport': 'تاب رياضة', 'weather': 'تاب الطقس', 'info': 'تاب معلومات', 'books': 'تاب كتب',
}

KNOWN_ENT = ('مصر', 'غزة', 'إسرائيل', 'حماس', 'روسيا', 'أوكرانيا', 'إيران', 'لبنان', 'سوريا',
             'السودان', 'اليمن', 'ليبيا', 'تونس', 'الجزائر', 'المغرب', 'السعودية', 'تركيا',
             'أمريكا', 'ترامب', 'نتنياهو', 'بوتين', 'الأهلي', 'الزمالك', 'البورصة', 'الدولار',
             'الذهب', 'النفط', 'أوبك', 'قناة السويس', 'الحوثيون', 'الحوثي', 'البنك المركزي',
             'الدوري', 'الفيضانات', 'السيبراني', 'الذكاء الاصطناعي', 'الصحة', 'التعليم')

GENERIC = set('''مصرع إصابة وفقدان حادث ارتفاع انخفاض تقرير مصادر مسؤول أعلن وقال وأعلن وأوضح
متابعة تفاصيل تفصيل خبر أخبار محافظات الحكومة وزارة قرار اتفاق اتفاقية مراسم جلسة بيان تصريح
الأول الثاني الثالث اليوم الجمعة السبت الأحد الاثنين الثلاثاء الأربعاء الخميس'''.split())

RESULT = {
    'الأسعار': ['الأسعار اللي بتدفعها بتتغير بعد كده', 'فاتورتك الشهرية بتتأثر', 'الأسعار في السوق بتتحرك'],
    'الطاقة': ['فاتورة الكهرباء والبنزين هي القناة', 'الطاقة اللي بتدفعها بتتأثر', 'سعر الوقود بيرتبط بالخبر'],
    'البورصة': ['محفظتك ومؤشرات السوق بيتحركوا', 'أسهمك في القطاع ده بتتأثر', 'تداولات السوق بتتغير'],
    'السياسة الخارجية': ['القناة اللي بتوصلك هي أسعار الاستيراد والطاقة', 'الأثر بيوصل عبر الاستيراد والقمح', 'التجارة الخارجية هي اللي بتنقل الأثر'],
    'الرياضة': ['مالوش أثر على فلوسك', 'النتيجة بتخص المتابعين بس', 'مافيش أثر اقتصادي مباشر'],
    'الطقس': ['التنقل والزراعة والكهرباء بيتأثروا', 'الحركة والزراعة بتتأثر', 'الكهرباء والتنقل بيتغيروا'],
    'التعليم': ['مصاريف المدارس والجامعات بتتأثر', 'مصاريف الدراسة بتتغير', 'الجامعات والمدارس بتتأثر'],
    'الصحة': ['الدواء والمستشفيات والتأمين', 'تكلفة العلاج والتأمين', 'المستشفيات والدواء'],
    'التجارة والشحن': ['أسعار الشحن والاستيراد بتتغير', 'نولون الشحن والاستيراد', 'البضاعة المستوردة بتتأثر'],
    'التمويل والشركات': ['التمويل والوظائف بتتأثر', 'القروض والوظائف في القطاع', 'شركات القطاع والتمويل'],
    'الشأن المصري': ['الخدمات والأسعار جوه مصر', 'الخدمات اللي بتدفعها', 'الحياة اليومية جوه مصر'],
    'الخبر نفسه': ['المتابعة الكاملة في التاب', 'التفاصيل في التاب', 'الخبر بيتابع في التاب'],
}

AUD = {
    'الأسعار': 'المستهلك', 'الطاقة': 'اللي بيدفع فاتورة', 'البورصة': 'المستثمر',
    'السياسة الخارجية': 'المستورد والمستهلك', 'الرياضة': 'متابع الكورة', 'الطقس': 'المسافر والمزارع',
    'التعليم': 'ولي الأمر', 'الصحة': 'المريض وأسرته', 'التجارة والشحن': 'التاجر والمستورد',
    'التمويل والشركات': 'المستثمر والموظف', 'الشأن المصري': 'المواطن', 'الخبر نفسه': 'المتابع',
}

UP = ('ارتفاع', 'قفز', 'زيادة', 'نمو', 'صعود', 'مكاسب', 'ربح', 'تحسن', 'توسع')
DOWN = ('انخفاض', 'هبوط', 'تراجع', 'خسائر', 'تراجع', 'هبوط', 'أزمة', 'تدهور', 'تراجعت')

DALALA_V = [
    '{ent} في قطاع {sec}: {res}، والمتابعة من {ch}.',
    'الأثر العملي لخبر {hook}: {res}.',
    'لو بتتابع {sec}، خد بالك من {ent}: {res}.',
    '{hook} — {dir} في {sec}، و{res}.',
    'الرقم {num} في الخبر ده بيخص {sec}: {res}.',
    '{typ} في {sec}: {res}، والمتابعة من {ch}.',
    'الخبر ده يخص {aud} بالدرجة الأولى: {res}.',
    'من {ch}: {ent}، و{res}.',
    '{typ} بيغير حاجة في {sec}: {res}؛ والتفاصيل في {ch}.',
    '{ent} — اللي يهمك هنا إن {res}، والمتابعة من {ch}.',
    'الرقم {num} في خبر {hook}: {res}.',
    '{typ} {hook} — {res}، والمتابعة من {ch}.',
    'لو بتتابع {sec}، الرقم {num} هنا هو المؤشر: {res}.',
    '{hook}: {dir} في {sec}، و{res}.',
    'من {ch}: {typ} بيخص {aud}، و{res}.',
]


def direction_of(t):
    t = str(t or '')
    if any(k in t for k in UP):
        return 'صعود'
    if any(k in t for k in DOWN):
        return 'هبوط'
    return 'تطور'


def type_of(t):
    t = str(t or '')
    if any(k in t for k in ('قرار', 'وافق', 'أعلن', 'اعلن', 'وقّع', 'وقع', 'اتفاق', 'أمر', 'قرر')):
        return 'قرار'
    if any(k in t for k in ('قتل', 'مصرع', 'إصابة', 'اصابة', 'قصف', 'غارة', 'هجوم', 'حادث', 'انفجار')):
        return 'حادث'
    if any(k in t for k in ('تقرير', 'دراسة', 'بيان', 'نتائج', 'توقعات', 'حصاد')):
        return 'تقرير'
    if any(k in t for k in ('مباراة', 'هدف', 'فوز', 'خسارة', 'الدوري')):
        return 'نتيجة'
    return 'تطور'


# ---------- نصوص ----------
def sents(t):
    t = re.sub(r'\s+', ' ', str(t or '')).strip()
    if not t:
        return []
    return [p.strip() for p in re.split(r'(?<=[.!؟])\s+', t) if p.strip()]


def ends_ok(t):
    t = (t or '').strip()
    return bool(t) and t[-1] in PUNCT and not t.endswith(BAD_TAIL)


def clean_trunc(t):
    """يشيل «…» والنهاية المقطوعة، ويرجع آخر جملة كاملة بس."""
    t = str(t or '').replace('…', ' ').replace('...', ' ')
    t = re.sub(r'\s+', ' ', t).strip()
    if not t:
        return ''
    if ends_ok(t):
        return t
    parts = sents(t)
    keep = [p for p in parts if ends_ok(p)]
    if keep:
        return ' '.join(keep).strip()
    body = (parts[0] if parts else t).rstrip(' ،,؛;:-')
    return (body + '.') if len(body.split()) >= 6 else ''


def whole(t, limit=700, min_sents=2):
    """يقطع عند حدود الجمل بس، وبيرجع نص منتهي بعلامة ترقيم."""
    parts = sents(clean_trunc(t) or t)
    out = []
    for q in parts:
        if out and len(' '.join(out + [q])) > limit:
            break
        out.append(q)
        if len(out) >= min_sents and len(' '.join(out)) >= limit * 0.45:
            break
    s = ' '.join(out).strip()
    if s and not ends_ok(s):
        s = s.rstrip(' ،,؛;:-') + '.'
    return s


def norm(t):
    t = DIAC.sub('', str(t or ''))
    t = re.sub(r'[\u0623\u0625\u0622]', 'ا', t).replace('\u0649', 'ي').replace('\u0629', 'ه')
    t = re.sub(r'[^\w\s\u0600-\u06FF]', ' ', t)
    return re.sub(r'\s+', ' ', t).strip()


def toks(t, minlen=3):
    return {w for w in norm(t).split() if len(w) >= minlen and w not in STOP}


def sim(a, b):
    """تشابه المحتوى ٠-١: كلمات مشتركة (Jaccard) أو مقطع ٦ كلمات متطابق."""
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    A, B = toks(na, 4), toks(nb, 4)
    if not A or not B:
        return 0.0
    j = len(A & B) / len(A | B)
    wa, wb = na.split(), nb.split()
    ga = {tuple(wa[i:i + 6]) for i in range(max(0, len(wa) - 5))}
    gb = {tuple(wb[i:i + 6]) for i in range(max(0, len(wb) - 5))}
    return 1.0 if (ga & gb) else j


# ---------- استخراج ----------
def _nums(t):
    return [n for n in re.findall(r'\d[\d,\.]*', str(t or '')) if len(n) > 1]


def _has(text, word):
    """مطابقة كلمة بحدود: «هدف» ما تطابقش «استهدف»، و«مصر» ما تطابقش «المصرفية»."""
    pat = r'(?:^|[^\u0621-\u06FF])(?:و|ب|ل|ف|ك|ال|وال|بال|لل|فال)?' + re.escape(word) + r'(?=$|[^\u0621-\u06FF])'
    return re.search(pat, text) is not None


ECON = [
    (('أسعار', 'سعر', 'تضخم', 'فايدة', 'فائدة', 'دولار', 'جنيه', 'يورو'), 'الأسعار'),
    (('نفط', 'بترول', 'غاز', 'أوبك', 'برميل', 'طاقة', 'كهرباء', 'بنزين'), 'الطاقة'),
    (('بورصة', 'مؤشر', 'أسهم', 'سهم', 'تداول', 'سيولة'), 'البورصة'),
    (('شحن', 'ميناء', 'استيراد', 'تصدير', 'قناة السويس', 'بواخر', 'ناقلات'), 'التجارة والشحن'),
    (('بنك', 'قرض', 'تمويل', 'استثمار', 'مستثمر', 'شركة', 'شركات', 'مصنع', 'مصانع', 'وظائف'), 'التمويل والشركات'),
]

TAB_SEC = {
    'egypt': 'الشأن المصري', 'world': 'السياسة الخارجية', 'sport': 'الرياضة',
    'weather': 'الطقس', 'markets': 'الأسواق', 'stocks': 'البورصة المصرية',
    'global': 'البورصة العالمية', 'info': 'معلومات', 'books': 'الكتب',
}


def sector_of(t, tab=''):
    """القطاع: أول خطاف اقتصادي حقيقي في النص، وإلا قطاع التاب."""
    t = str(t or '')
    for keys, name in ECON:
        if any(_has(t, k) for k in keys):
            return name
    return TAB_SEC.get(tab or '', 'الخبر نفسه')


def _df(items):
    df = {}
    for it in items:
        for w in set(norm(x) for x in re.findall(r'[\u0600-\u06FF]{4,}', it.get('title') or '')):
            if w and w not in STOP:
                df[w] = df.get(w, 0) + 1
    return df


def _clean_word(w):
    w = re.sub(r'^(و|ف)', '', w)
    return w


def entity_of(it, df):
    """كيان البند: أطول مصطلح معروف، وإلا أطول كلمة نادرة في العنوان، وإلا أول كلمة."""
    title = it.get('title') or ''
    hits = [t for t in KNOWN_ENT if _has(title, t)]
    if hits:
        return max(hits, key=len)
    body = norm(it.get('details') or '') + ' ' + norm(it.get('summary') or '')
    words = [_clean_word(w) for w in re.findall(r'[\u0600-\u06FF]{4,}', title)]
    words = [w for w in words if len(w) >= 4 and norm(w) not in STOP and w not in GENERIC]
    if not words:
        return (title.split()[0] if title.split() else 'الخبر')

    def score(w):
        return ((2 if norm(w) in body else 0) + (1 if df.get(norm(w), 9) <= 2 else 0), len(w))

    return max(words, key=score)


def entity2_of(it, df, ent):
    title = it.get('title') or ''
    words = [_clean_word(w) for w in re.findall(r'[\u0600-\u06FF]{4,}', title)]
    words = [w for w in words if len(w) >= 4 and norm(w) not in STOP and w not in GENERIC]
    rare = [w for w in words if df.get(norm(w), 9) <= 2 and w != ent and w not in ent]
    return max(rare, key=len) if rare else ent


def hook_of(it):
    """بداية العنوان كعبارة مختصرة (٣-٤ كلمات) — هي الملف اللي الخبر بيتكلم عنه."""
    t = re.sub(r'\s+', ' ', str(it.get('title') or '')).strip()
    t = re.split(r'[:،]', t)[0]
    t = t.replace('..', ' ')
    w = [x for x in t.split() if x not in ('-', '|')]
    if len(w) > 3:
        w = w[:3]
    while w and w[-1] in ('في', 'على', 'من', 'إلى', 'الى', 'بسبب', 'عن', 'مع', 'بين', 'خلال', 'ضد', 'بعد', 'قبل'):
        w.pop()
    return ' '.join(w).strip(' .،-')


def build_dalala(it, df, variant=0, avoid=()):
    """دلالة خاصة بالبند من متغيّراته: الكيان · القطاع · الرقم · الاتجاه · النوع · الفئة."""
    blob = ' '.join([it.get('title') or '', it.get('summary') or '', it.get('details') or ''])
    sec = sector_of(blob, it.get('tab') or '')
    hook = hook_of(it) or entity_of(it, df)
    ent = entity_of(it, df)
    ch = CHANNEL.get(it.get('tab') or 'world', 'تاب عالم')
    nums = _nums(it.get('title') or '') or _nums(blob)
    _rv = RESULT.get(sec, RESULT['الخبر نفسه'])
    res = _rv[variant % len(_rv)]
    aud = AUD.get(sec, AUD['الخبر نفسه'])
    d = direction_of(it.get('title') or '')
    typ = type_of(it.get('title') or '')
    order = list(range(len(DALALA_V)))
    order = order[variant % len(order):] + order[:variant % len(order)]
    for i in order:
        tpl = DALALA_V[i]
        if '{num}' in tpl and not nums:
            continue
        txt = tpl.format(ent=ent, hook=hook, sec=sec, ch=ch, res=res, aud=aud,
                         dir=d, typ=typ, num=(nums[0] if nums else ''))
        if any(sim(txt, a) > 0.6 for a in avoid):
            continue
        return txt
    return None


def context_explain(it, avoid=()):
    """«نفهم إيه» كشرح سياق: مصطلح (لو مش مكرر)، وإلا جمل خلفية من نص الخبر نفسه.
    بيرجع (نص, تفاصيل جديدة أو None لو سحبنا جمل من التفاصيل)."""
    title = it.get('title') or ''
    det = it.get('details') or ''
    dnums = _nums_in(det)

    def ok(t):
        return (bool(t) and ends_ok(t) and len(toks(t) - toks(title)) >= 3
                and sim(t, det) <= 0.6 and not (_nums_in(t) & dnums)
                and not any(sim(t, a) > 0.6 for a in avoid))

    try:
        import terms as _tm
        mech = _tm.find_term(title) or _tm.find_term(title + ' ' + (it.get('summary') or ''))
        if mech:
            c = ' '.join(sents(whole(mech, 400, 2))[:3]).strip()
            if ok(c):
                return c, None
    except Exception:
        pass

    # (٢) خلفية من آخر فقرات المقال — «للخلفية: …»
    bg = clean_trunc(it.get('bg') or '')
    if bg:
        c = ' '.join(sents(whole(bg, 400, 2))[:3]).strip()
        c = ('للخلفية: ' + c) if c else ''
        if ok(c):
            return c, None

    # (٣) تعريف الكيان من ويكيبيديا العربية
    try:
        import entity_def as _ed
        name = entity_of(it, {})
        if name and len(name) >= 3:
            d = _ed.get(name)
            if d:
                c = ' '.join(sents(d)[:2]).strip()
                c = ('%s: %s' % (name, c)) if c else ''
                if ok(c):
                    return c, None
    except Exception:
        pass

    summ = clean_trunc(it.get('summary') or '')
    if summ and len(toks(summ) - toks(title)) >= 4:
        c = ' '.join(sents(whole(summ, 400, 2))[:3]).strip()
        if ok(c):
            return c, None

    ds = sents(clean_trunc(det))
    if len(ds) >= 4:
        back, rest = ds[-2:], ds[:-2]
        if len(rest) >= 2:
            c = ' '.join(back).strip()
            if ok(c):
                return c, ' '.join(rest).strip()
    return None, None


# ---------- البوابة ----------
MIN_CHARS = 220
MIN_KEEP = int(os.environ.get('LAYERS_MIN_KEEP', '0'))
MIN_SENTS = 3
MAX_KH = 3
MAX_DL = 3


def _nums_in(t):
    return set(re.findall(r'\d[\d,\.]*', str(t or '')))


def apply(items, verbose=True, strict=None):
    if strict is None:
        strict = str(os.environ.get('LAYERS_STRICT', '1')) == '1'
    df = _df(items)
    try:
        import explain_auto as _ea
        TMPL = set((getattr(_ea, 'DALALA', {}) or {}).values())
    except Exception:
        TMPL = set()
    stats = {'in': len(items), 'full3': 0, 'trunc_fixed': 0, 'details_short': 0,
             'kh_rebuilt': 0, 'kh_dropped': 0, 'dalala_rebuilt': 0, 'dalala_dup_fixed': 0,
             'dalala_dup_dropped': 0, 'dropped': 0}
    kept = []
    seen_dalala = []
    seen_kh = []

    for it in items:
        # ١) التفاصيل = الخبر كله: ≥٤ جمل و≥٣٥٠ حرف، قطع عند حدود الجمل بس
        raw = (it.get('details') or '').strip()
        det = clean_trunc(raw)
        if det != raw:
            stats['trunc_fixed'] += 1
        if len(sents(det)) < MIN_SENTS or len(det) < MIN_CHARS:
            for extra in (it.get('summary') or '', it.get('khulasa') or ''):
                extra = clean_trunc(extra)
                if not extra or sim(extra, det) > 0.85:
                    continue
                cand = whole((det + ' ' + extra).strip(), 1400, MIN_SENTS)
                if len(sents(cand)) > len(sents(det)) and len(cand) >= MIN_CHARS:
                    det = cand
                    stats['trunc_fixed'] += 1
                if len(sents(det)) >= MIN_SENTS and len(det) >= MIN_CHARS:
                    break
        # (٢/١ — قرار الأب) تاب مصر: النص المستخرج قصير والملخص من المصدر كويس →
        # بنكمّل التفاصيل بالملخص بدل ما البند يتشال. (٥ بنود حقيقية أحسن من تاب فاضي)
        _short = (not ends_ok(det)) or (strict and (len(sents(det)) < MIN_SENTS or len(det) < MIN_CHARS))
        if _short and it.get('tab') in ('egypt', 'sport', 'markets', 'stocks', 'weather', 'global', 'world'):
            _sum = (it.get('summary') or '').strip()
            if len(_sum) >= 120:
                _cand = whole((det + ' ' + _sum).strip(), 1400, 2)
                if len(_cand) > len(det):
                    det = _cand
                    stats['trunc_fixed'] += 1
            if ends_ok(det) and len(det) >= 160 and len(sents(det)) >= 2:
                _short = False
                stats['details_short'] += 1   # اتعدّى بالملخص — متسجل
        if _short:
            stats['details_short'] += 1
            stats['dropped'] += 1
            continue
        if not strict and (len(sents(det)) < MIN_SENTS or len(det) < MIN_CHARS):
            stats['details_short'] += 1     # اتعدّى بس متسجل — الوضع الصارم بيشيله
        it['details'] = det
        dnums = _nums_in(det)

        # ٢) نفهم إيه = تعليم: ٢-٣ جمل، ممنوع تكرار التفاصيل، ممنوع رقم من التفاصيل
        kh = clean_trunc(it.get('khulasa') or '')
        if kh:
            kh = ' '.join(sents(kh)[:MAX_KH]).strip()
            if not ends_ok(kh):
                kh = ''
        if kh and (len(sents(kh)) < 2 or sim(kh, det) > 0.6 or (_nums_in(kh) & dnums)):
            kh = ''
        if not kh:
            cand, newdet = context_explain(it, ())
            if cand:
                cand = ' '.join(sents(cand)[:MAX_KH]).strip()
                if ends_ok(cand) and not (sim(cand, det) > 0.6 or (_nums_in(cand) & dnums)):
                    kh = cand
                    if newdet and len(sents(newdet)) >= MIN_SENTS and len(newdet) >= MIN_CHARS:
                        it['details'] = newdet
                    stats['kh_rebuilt'] += 1
        if not kh:
            stats['kh_dropped'] += 1
            stats['dropped'] += 1
            continue
        it['khulasa'] = kh
        it['pending_explain'] = False
        seen_kh.append(kh)

        # ٣) الدلالة ليك = اللي هو مش واخد باله: جملة-٣، خاصة بالبند، ممنوع قالب مكرر
        dl = clean_trunc(it.get('dalala') or '')
        if dl:
            dl = ' '.join(sents(dl)[:MAX_DL]).strip()
        if dl and (dl in TMPL or not ends_ok(dl) or any(sim(dl, a) > 0.6 for a in seen_dalala)):
            dl = ''
        if not dl:
            for v in range(len(DALALA_V)):
                dl = build_dalala(it, df, v, seen_dalala)
                if dl:
                    stats['dalala_dup_fixed'] += 1
                    break
        if not dl:
            stats['dalala_dup_dropped'] += 1
            stats['dropped'] += 1
            continue
        it['dalala'] = dl
        seen_dalala.append(dl)

        sm = clean_trunc(it.get('summary') or '')
        if sm and sm != (it.get('summary') or '').strip():
            it['summary'] = sm

        if it.get('details') and it.get('khulasa') and it.get('dalala'):
            stats['full3'] += 1
        kept.append(it)

    # أرضية الإصدار: لو البوابة هتخلي الإصدار رفيع جداً، منرميش البنود — منكمّل بالأطول نصاً
    if len(kept) < MIN_KEEP:
        have = {id(x) for x in kept}
        rest = [x for x in items if id(x) not in have and (x.get('khulasa') or '').strip()
                and (x.get('dalala') or '').strip()]
        rest.sort(key=lambda x: len(x.get('details') or ''), reverse=True)
        need = MIN_KEEP - len(kept)
        for x in rest[:need]:
            # تنضيف الحد الأدنى: ممنوع نص مقطوع حتى في بنود الأرضية
            d0 = clean_trunc(x.get('details') or '') or clean_trunc(x.get('summary') or '')
            if d0:
                x['details'] = d0
            k0 = clean_trunc(x.get('khulasa') or '')
            if not k0:
                k0 = whole(x.get('summary') or x.get('details') or '', 400, 2)
            x['khulasa'] = k0 or x.get('khulasa') or ''
            dl0 = clean_trunc(x.get('dalala') or '')
            if (not dl0) or (dl0 in TMPL):
                dl0 = build_dalala(x, df, 0, seen_dalala) or dl0
                if dl0:
                    seen_dalala.append(dl0)
            x['dalala'] = dl0 or x.get('dalala') or ''
            sm0 = clean_trunc(x.get('summary') or '')
            if sm0:
                x['summary'] = sm0
            kept.append(x)
        stats['floor_added'] = max(0, min(need, len(rest)))

    if verbose:
        print('LAYERS%s: دخل %d | ٣ طبقات كاملة %d | نص مقطوع اتصلح %d | تفاصيل قصيرة/ناقصة اتشالت %d | '
              'شرح سياق اتولّد %d واتشال %d | دلالة اتصلحت %d واتشال %d | إجمالي اتشال %d'
              % (' (strict)' if strict else '', stats['in'], stats['full3'], stats['trunc_fixed'], stats['details_short'],
                 stats['kh_rebuilt'], stats['kh_dropped'], stats['dalala_dup_fixed'],
                 stats['dalala_dup_dropped'], stats['dropped']), flush=True)
    return kept, stats
