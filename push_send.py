#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""إرسال Web Push (VAPID) لتطبيق نبض.

الاستخدام:
  python3 push_send.py --add /tmp/sub.json      # يحفظ اشتراك جديد
  python3 push_send.py --test                   # إشعار تجريبي
  python3 push_send.py --breaking               # يبعت الأخبار العاجلة الجديدة بس
  python3 push_send.py --list                   # يعرض عدد الاشتراكات
"""
import json, os, re, sys, datetime

VAULT = '/home/sandbox/.vault/vapid-nabd'
EDITION_TS = ''          # وقت إصدار news.json اللي الدورة شغالة عليه (يتحسب في كل تشغيل)
PRIV = os.path.join(VAULT, 'private.pem')
SUBS = os.path.join(VAULT, 'subs.json')
SENT = os.path.join(VAULT, 'sent.json')
HERE = os.path.dirname(os.path.abspath(__file__))
APP = 'https://ehabammar56-arch.github.io/akhbar/'


def load(path, default):
    try:
        return json.load(open(path, encoding='utf-8'))
    except Exception:
        return default


def save(path, obj):
    tmp = path + '.tmp'
    json.dump(obj, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def subs():
    return load(SUBS, [])



PUSHLOG = os.path.join(HERE, 'pushlog.json')


SRC_AR = {
    'cnn عربية': 'سي إن إن عربية',
    'rt عربية': 'آر تي عربية',
    'rt عربية رياضة': 'آر تي عربية',
    'bbc عربي': 'بي بي سي عربي',
    'filgoal': 'فيل جول',
    'kooora': 'كورة',
    'anadolu ajansı': 'الأناضول',
    'anadolu ajansi': 'الأناضول',
    'sky news arabia': 'سكاي نيوز عربية',
    'france24': 'فرانس 24',
    'dw عربية': 'دي دبليو عربية',
    'aljazeera': 'الجزيرة',
    'euronews': 'يورونيوز',
    'investing': 'إنفستنج',
    'investingcom': 'إنفستنج',
    'annahar': 'النهار',
    'alnahar': 'النهار',
    'youm7': 'اليوم السابع',
    'elbalad': 'صدى البلد',
    'sada elbalad': 'صدى البلد',
    'masrawy': 'مصرواي',
    'vetogate': 'فيتو',
    'aawsat': 'الشرق الأوسط',
    'asharq alawsat': 'الشرق الأوسط',
    'alarabiya': 'العربية',
    'alhurra': 'الحرة',
    'mubasher': 'مباشر',
    'alborsaanews': 'جريدة البورصة',
    'amwal': 'جريدة المال',
    'almal': 'جريدة المال',
    'alkhaleej': 'الخليج',
    'ahram': 'الأهرام',
    'akhbarelyom': 'أخبار اليوم',
    'madamasr': 'مدى مصر',
    'yallakora': 'يلاكورة',
    '365scores': '365 سكورز',
    'shorouknews': 'الشروق',
    'almasryalyoum': 'المصري اليوم',
}


def _arabic_source(name, url=''):
    """اسم المصدر بالعربي. مطابقة دقيقة على الخريطة (اسم أو دومين)، وأي مصدر مش معروف بيرجع فاضي عشان سطر المصدر يتشال."""
    n = re.sub(r'\s+', ' ', (name or '')).strip()
    if n and not re.search(r'[A-Za-z]', n):
        return n

    def norm(x):
        return re.sub(r'[^a-z0-9]', '', (x or '').lower())

    host = ''
    try:
        host = (url or '').split('/')[2].lower().replace('www.', '')
    except Exception:
        host = ''
    label = host.split('.')[0] if host else ''
    table = {}
    for k, v in SRC_AR.items():
        table.setdefault(norm(k), v)
    for cand in (norm(n), norm((n or '').split('.')[0]), norm(host), norm(label)):
        if cand and cand in table:
            return table[cand]
    # مش في خريطة push_send: نستخدم خريطة المصادر الموحّدة (اسم مقروء، مش دومين خام)
    try:
        from fix_sources import pretty
        pretty_name = pretty(n or host)
        if pretty_name:
            return pretty_name
    except Exception:
        pass
    return host or n


FALLBACK_MARK = 'التفاصيل في المصدر'


# كلام سقط من صفحة المصدر (تعليق صورة، حقوق، «اقرأ أيضا») — مش خلاصة.
JUNK_BODY = re.compile(r'صورة أرشيفية|صور(?:ة)? أرشيف|تصوير\s*:|اقرأ أيض|اقرأ أيضاً|حقوق النشر|'
                       r'جميع الحقوق محفوظة|\bA A\b|^وزارة الخارجية المصرية\s*-')


def _balanced(t):
    """يقفل أي قوس/علامة اتفتحت واتقفلت غلط (٣١/١٢ — إشعار جاوة طلع «USGS).» من غير فتح)."""
    pairs = [('(', ')'), ('[', ']'), ('«', '»'), ('"', '"')]
    out = t
    for op, cl in pairs:
        if out.count(cl) > out.count(op):
            # قووس قافلة زيادة: نشيل الزيادة من الأول
            extra = out.count(cl) - out.count(op)
            for _ in range(extra):
                i = out.find(cl)
                if i < 0:
                    break
                out = (out[:i] + out[i + 1:]).strip()
        elif out.count(op) > out.count(cl):
            out = out + cl * (out.count(op) - out.count(cl))
    return out


def _starts_mid(t):
    """جملة مقطوعة من أولها: بتبدأ برقم/قوس قافل/علامة، أو فيها قوس قافل من غير فتح."""
    t = (t or '').strip()
    if not t:
        return True
    if re.match(r'^[\d\)\]\»"\.,،؛]', t):
        return True
    return False


def _cut_sentence(t, limit=140):
    """قطع عند نهاية جملة أو فاصلة — مش في نص جملة ولا جوه قوس."""
    t = re.sub(r'\s+', ' ', t).strip()
    if len(t) <= limit:
        return _balanced(t)
    # أول جملة كاملة لو مش أطول من الحد
    parts = re.split(r'(?<=[.!؟])\s+', t)
    if parts and len(parts[0]) >= 25 and (len(parts[0]) <= limit or len(parts[0]) <= 180):
        return _balanced(parts[0])
    # أطول بند ينتهي بفاصلة/وقف قبل الحد
    window = t[:limit]
    cut = max(window.rfind('،'), window.rfind('؛'), window.rfind(':'))
    if cut >= 60:
        return _balanced(window[:cut].rstrip()) + '…'
    cut2 = window.rfind(' ')
    if cut2 >= 40:
        return _balanced(window[:cut2].rstrip()) + '…'
    return _balanced(t)


def _one_sentence(it):
    for key in ('khulasa', 'summary'):
        t = re.sub(r'\s+', ' ', (it.get(key) or '')).strip()
        if FALLBACK_MARK in t:
            continue   # «التفاصيل في المصدر» مش جسم حقيقي — إيهاب رفضه
        if JUNK_BODY.search(t):
            continue   # تعليق صورة/حقوق — مش محتوى
        if len(t) < 25:
            continue
        if _starts_mid(t):
            # (٣١/١٢) خلاصة مقطوعة من أولها → ناخد أول جملة من الملخص الكامل
            alt = re.sub(r'\s+', ' ', (it.get('summary') or '')).strip()
            if len(alt) >= 25 and not _starts_mid(alt):
                t = alt
            else:
                continue
        return _cut_sentence(t)
    return ''


def _mag_note(title, body):
    """رقمين متضادين في نفس الإشعار: لو العنوان فيه قوة زلزال والمتن فيه رقم تاني،
    نكتب مصدر الرقم التاني صريح بدل ما يبانوا غلط (طلب الأب ٣١/١٢ ٥:١٩ص)."""
    try:
        mt = re.findall(r'بقوة\s*([0-9]+(?:[.,][0-9]+)?)', title or '')
        mb = re.findall(r'بقوة\s*([0-9]+(?:[.,][0-9]+)?)', body or '')
        if not mt or not mb:
            return body
        a = mt[0].replace('،', '.')
        b = mb[0].replace('،', '.')
        if a == b:
            return body
        # لو المتن أصلاً بينسب الرقم لجهة (USGS)، مفيش داعي نكرر — النسبة نفسها بتفرّق الرقمين
        if 'USGS' in (body or ''):
            return body
        note = ' · (المصدر التاني سجّلها %s)' % b
        if note in body:
            return body
        return body + note
    except Exception:
        return body


def build_notice(head, it, extra_src='', url='', urgent=True):
    """نص الإشعار: عنوان واضح + جملة واحدة مفهومة (ولو مفيش جملة، العنوان نفسه)."""
    head = re.sub(r'\s+', ' ', (head or '')).strip()
    # المصادر بتحط «عاجل |» أو «عاجل:» في العنوان، فبنتشالها عشان ميبقاش «عاجل: عاجل»
    head = re.sub(r'^(?:عاجل|عااااجل|breaking)\s*[:|\-\u2013\u2014]+\s*', '', head, flags=re.I).strip()
    head = re.sub(r'^\W+', '', head).strip()
    src = _arabic_source(it.get('source') or extra_src, url or it.get('url') or '')
    tabs = it.get('tabs') or ([it.get('tab')] if it.get('tab') else [])
    tnames = [TAB_AR[t] for t in tabs if t in TAB_AR]
    tail = (' · تاب ' + ' و'.join(tnames)) if tnames else ''
    # (٣١/١٢) عنوان مقطوع بـ«..»: نقصّه عند آخر كلمة كاملة، وممنوع نكمّله من متن الخبر
    truncated = bool(re.search(r'(\.\.|\u2026)\s*$', head))
    if truncated:
        head = re.sub(r'(\.\.|\u2026)+\s*$', '', head).strip()
        head = re.sub(r'[\s،,؛;:\-]+$', '', head).strip()
    sentence = _one_sentence(it)
    if truncated and sentence and len(head) < 25:
        sentence = ''
    if not sentence:
        # (٢٩/١٢ — قرار الأب) مفيش خلاصة → جسم من العنوان + المصدر، مش شطب.
        # «التفاصيل في المصدر» لسه ممنوعة: ده عنوان الخبر نفسه + اسم المصدر.
        body = head + (' — ' + src if src else '') + tail
        return ('عاجل: ' + head if urgent else head), body
    body = _mag_note(head, sentence) + (' — ' + src if src else '') + tail
    body = re.sub(r'\s*(\.\.|\u2026)+\s*', ' ', body).strip()   # (٣١/١٢) ممنوع «..» في آخر النص
    return ('عاجل: ' + head if urgent else head), body


_REASON_COUNTS = {}   # (٢٩/١٢ م٢) عدّاد أسباب الشطب في الدورة — في الذاكرة، مش من pushlog


def log_push(title, body, url='', skipped_reason='', deduped=''):
    if skipped_reason:
        _REASON_COUNTS[skipped_reason] = _REASON_COUNTS.get(skipped_reason, 0) + 1
    items = load(PUSHLOG, [])
    rec = {'ts': datetime.datetime.now().astimezone().replace(microsecond=0).isoformat(),
           'ed': EDITION_TS, 'title': title, 'body': body, 'url': url}
    if skipped_reason:
        rec['skipped'] = skipped_reason
    if deduped:
        rec['deduped'] = deduped
    items.append(rec)
    items = items[-600:]   # (٢٩/١٢ م٢) ٦٠٠ سطر = يوم كامل، عشان كشف اليوم يبقى كامل
    save(PUSHLOG, items)
    # الملف لازم يبقى في الموقع المنشور عشان المراجع يقراه
    try:
        import subprocess
        subprocess.run(['python3', '/downloads/push_repo.py', 'pushlog.json'],
                       cwd='/tmp', check=False, capture_output=True, timeout=60)
    except Exception as e:
        print('pushlog push fail', e, file=sys.stderr)


AR_STOP = set("""من في على إلى عن مع هذا هذه ذلك التي الذي اللي كل بعد قبل بين عند لدى حول خلال دون ضد منذ حتى أو و ثم لكن أن إن ما لا لم لن هو هي هم كان كانت يكون تكون قد لقد كما كذلك أيضا فقط غير سوى بعض أي أية نفس ذات حيث بينما أثناء نحو""".split())


def _norm_ar(t):
    t = re.sub(r'[\u064B-\u0652\u0670]', '', t or '')      # تشكيل
    t = re.sub(r'[أإآ]', 'ا', t).replace('ى', 'ي').replace('ة', 'ه')
    t = re.sub(r'[^\w\s]', ' ', t)
    return re.sub(r'\s+', ' ', t).strip().lower()


SKIP_WORDS = set("""عاجل عاجله البلد صدي مصراوي اليوم السابع الشروق الاهرام فيتو المصري بوابة اخبار اموال الغد جريده البورصه الوطن الجزيره سكاي نيوز فرانس بي بي سي سي ان ان عربيه عربي رياضه تقرير فيديو صور بالفيديو""".split())


def _stem(w):
    w = re.sub(r'^ال', '', w)
    w = re.sub(r'(ه|و|ين|ات|يه|ون|ها|هم)$', '', w)
    return w


def _keys(t):
    out = set()
    for w in _norm_ar(t).split():
        if len(w) < 3 or w in AR_STOP or w.isdigit() or w in SKIP_WORDS:
            continue
        st = _stem(w)
        if len(st) < 3 or st in SKIP_WORDS:
            continue
        out.add(st)
    return out


def _similar(a, b):
    ka, kb = _keys(a), _keys(b)
    if not ka or not kb:
        return 0.0
    inter = len(ka & kb)
    ratio = inter / max(1, min(len(ka), len(kb)))
    # 3 كلمات مفتاحية مشتركة أو أكتر = نفس الواقعة غالبًا
    if inter >= 3 and ratio >= 0.4:
        return max(ratio, 0.62)
    return ratio


def _nums(t):
    return set(re.findall(r'\d+', t or ''))


SRC_RANK = ['صدى البلد', 'مصراوي', 'اليوم السابع', 'الشروق', 'الأهرام', 'فيتو', 'المصري اليوم',
            'بوابة أخبار اليوم', 'أموال الغد', 'جريدة البورصة', 'الوطن', 'الجزيرة', 'سكاي نيوز عربية',
            'فرانس 24', 'بي بي سي عربي', 'سي إن إن عربية', 'آر تي عربية']


def _src_rank(name):
    n = (name or '').strip()
    for i, s in enumerate(SRC_RANK):
        if s and s in n:
            return i
    return len(SRC_RANK) + 5


PLACES = ['غزة', 'رفح', 'خان يونس', 'دير البلح', 'إيران', 'طهران', 'إسرائيل', 'تل أبيب', 'لبنان', 'بيروت',
          'سوريا', 'دمشق', 'العراق', 'بغداد', 'اليمن', 'صنعاء', 'السعودية', 'جدة', 'الرياض', 'الإمارات',
          'الكويت', 'قطر', 'البحرين', 'عمان', 'الأردن', 'مصر', 'القاهرة', 'الجيزة', 'الإسكندرية', 'المنوفية',
          'المنيا', 'أسيوط', 'سوهاج', 'قنا', 'الأقصر', 'أسوان', 'السويس', 'بورسعيد', 'دمياط', 'الدقهلية',
          'الشرقية', 'الغربية', 'البحيرة', 'كفر الشيخ', 'الفيوم', 'بني سويف', 'سيناء', 'شمال سيناء',
          'جنوب سيناء', 'البحر الأحمر', 'مطروح', 'الوادي الجديد', 'القليوبية', 'الإسماعيلية', 'ليبيا',
          'تونس', 'الجزائر', 'المغرب', 'السودان', 'تركيا', 'روسيا', 'أوكرانيا', 'أمريكا', 'واشنطن',
          'الصين', 'اليابان', 'فرنسا', 'ألمانيا', 'بريطانيا', 'إيطاليا', 'إسبانيا', 'فنزويلا']

EVENT_TYPES = {
    'وفاة': ['وفاة', 'وفيات', 'توفي', 'توفيت', 'مصرع', 'لقي مصرعه', 'قتل', 'مقتل', 'شهيد', 'شهداء', 'قتلى', 'جثة'],
    'إصابة': ['إصابة', 'إصابات', 'أصيب', 'جرح', 'جرحى', 'مصاب', 'مصابين'],
    'انفجار': ['انفجار', 'تفجير', 'اغتيال', 'استهداف', 'عملية'],
    'قصف': ['قصف', 'غارة', 'غارات', 'ضربة', 'ضربات', 'مسيّرة', 'مسيرة'],
    'حريق': ['حريق', 'حرائق', 'اشتعال'],
    'اتفاق': ['اتفاق', 'اتفاقية', 'توقيع', 'بروتوكول', 'مذكرة تفاهم'],
    'تصريح': ['قال', 'أكد', 'أعلن', 'صرح', 'تصريح', 'حذر', 'دعا'],
    'نتيجة': ['فوز', 'يفوز', 'كسب', 'خسارة', 'خسر', 'تعادل', 'هدف', 'أهداف', 'مباراة'],
    'أسعار': ['سعر', 'أسعار', 'استقر', 'ارتفع', 'تراجع', 'انخفض', 'جنيه', 'دولار'],
    'قرار': ['قرار', 'قرارات', 'حكم', 'حبس', 'اعتقال', 'توقيف', 'إخلاء'],
}

def _ar_digits(t):
    return (t or '').translate(str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789'))


def _event_count(t):
    """رقم الحدث: أول رقم قريب (خلال 20 حرف) من كلمة نوع حدث، في أول 120 حرف.

    الأرقام الكبيرة (≥1000) بتتجاهل لأنها غالبًا حصيلة تراكمية في آخر الخبر، مش رقم الواقعة.
    """
    t = _nz(_ar_digits(t or ''))[:120]
    for name, words in EVENT_TYPES.items():
        for w in words:
            for m in re.finditer(re.escape(_nz(w)), t):
                seg = t[max(0, m.start() - 18): m.end() + 18]
                for d in re.findall(r'\d+', seg):
                    v = int(d)
                    if v < 1000:
                        return v
    return None


def _event_sig(text):
    """بصمة الواقعة: (المكان، نوع الحدث، الأرقام)."""
    t = _nz(_ar_digits(text or ''))
    place = ''
    for p in PLACES:
        if _nz(p) in t:
            place = _nz(p)
            break
    etype = ''
    for name, words in EVENT_TYPES.items():
        for w in words:
            if _nz(w) in t:
                etype = name
                break
        if etype:
            break
    return place, etype, _event_count(t)


GENERIC_TOKENS = set('عاجل أعلن أعلنت إقالة قال قالت أكد أكدت مصادر مصدر اليوم أمس غدا بعد قبل خلال حول ضمن بشأن الذي التي منهم فيه فيها عليه عليها بين لدى لكن حيث كما منذ حتى هذا هذه ذلك تلك نحو دون ضد مع شهد يشهد'.split())


def _name_tokens(t):
    return set(w for w in re.findall(r'[\u0621-\u064A]{4,}', _nz(t or '')) if w not in GENERIC_TOKENS)


def _shared_names(a, b, min_shared=3):
    """أسماء/كلمات مميزة مشتركة بين النصين — دليل إنهم بيتكلموا عن نفس الواقعة."""
    return len(_name_tokens(a) & _name_tokens(b)) >= min_shared


TAB_AR = {'egypt': 'مصر', 'world': 'عالم', 'sport': 'رياضة', 'markets': 'أسواق',
          'stocks': 'البورصة المصرية', 'global': 'البورصة العالمية', 'weather': 'الطقس'}


def _ent_same(a, b):
    """بصمة الواقعة بالكيانات: أسماء مميزة مشتركة + مكان/سنة — مش صياغة العنوان."""
    na, nb = _name_tokens(a), _name_tokens(b)
    shared = na & nb
    if len(shared) >= 3:
        return True
    if len(shared) < 2:
        return False
    pa, _, _ = _event_sig(a)
    pb, _, _ = _event_sig(b)
    if pa and pb:
        return pa == pb
    ya = set(re.findall(r'\b(19|20)\d{2}\b', a or ''))
    yb = set(re.findall(r'\b(19|20)\d{2}\b', b or ''))
    if ya and yb:
        return bool(ya & yb)
    return True


def _title_sim(a, b):
    """تشابه العنوانين: تقاطع الكلمات المفتاحية ÷ أصغر عنوان (بعد شيل كلمات الربط)."""
    ka, kb = _keys(a or ''), _keys(b or '')
    if not ka or not kb:
        return 0.0
    return len(ka & kb) / float(min(len(ka), len(kb)))


def _canon(u):
    u = (u or '').strip().lower().split('#')[0].split('?')[0]
    u = re.sub(r'^https?://', '', u)
    u = re.sub(r'^www\.', '', u)
    return u.rstrip('/')


def _same_story(a, b, ua=None, ub=None):
    """نفس الخبر؟ العنوان بس — نفس الرابط أو تشابه عنوان ≥ ٧٥٪. مفيش مكان/نوع/أرقام."""
    if ua and ub and _canon(ua) == _canon(ub):
        return True
    if not a or not b:
        return False
    return _title_sim(a, b) >= 0.75


def _event_cmp(a, b):
    """(نفس الحدث؟, رقم الحدث في أ, رقم الحدث في ب)"""
    pa, ta, na = _event_sig(a)
    pb, tb, nb = _event_sig(b)
    same = bool(pa and pb and ta and tb and pa == pb and ta == tb)
    return same, na, nb


def _is_dup(title, body, refs, url=None):
    """قاعدة نهائية (٢٥/١٢): التكرار على العنوان بس.

    يتلغي لو: نفس الـURL/canonical، أو تشابه العنوان ≥ ٧٥٪ (تقاطع كلمات العنوان بعد شيل كلمات الربط).
    مفيش أي مقارنة على المكان أو نوع الحدث أو الأرقام — أي حاجة أقل من كده يتبعت.
    refs: [(عنوان, نص, وقت الإرسال, رابط)]
    """
    cur = _canon(url)
    best = 0.0
    best_rt, best_ts = '', None
    for ref in refs:
        ref = list(ref)
        rt = (ref[0] if len(ref) > 0 else '') or ''
        ts = ref[2] if len(ref) > 2 else None
        ru = ref[3] if len(ref) > 3 else None
        if cur and ru and _canon(ru) == cur:
            return 'dup', 'نفس الرابط (المرجع: «%s» %s)' % (
                rt[:50], ts.strftime('%H:%M') if ts else '—')
        sim = _title_sim(title, rt)
        if sim > best:
            best, best_rt, best_ts = sim, rt, ts
    if best >= 0.65:
        return 'dup', 'تشابه %d%% في العنوان مع «%s» %s' % (
            int(best * 100), best_rt[:50], best_ts.strftime('%H:%M') if best_ts else '—')
    # (٣١/١٢ — طلب الأب) تجميع بالحدث مش بالعنوان: نفس الكيانات + خلال ٦ ساعات = إشعار واحد
    for ref in refs:
        ref = list(ref)
        rt = (ref[0] if len(ref) > 0 else '') or ''
        rb = (ref[1] if len(ref) > 1 else '') or ''
        ts = ref[2] if len(ref) > 2 else None
        try:
            if _ent_same((title or '') + ' ' + (body or ''), rt + ' ' + rb):
                return 'dup', 'نفس الواقعة (نفس الكيانات) مع «%s» %s' % (
                    rt[:50], ts.strftime('%H:%M') if ts else '—')
        except Exception:
            continue
    return '', ''


SENT_TITLES = os.path.join(HERE, '.sent_titles.json')


def _tkey(t):
    t = re.sub(r'[\u064B-\u0652\u0670\u0640]', '', (t or ''))
    t = re.sub(r'^\s*(عاجل|عااااجل|breaking)\s*[:|\-–—]+\s*', '', t, flags=re.I)
    t = re.sub(r'[^\u0600-\u06FFA-Za-z0-9 ]', ' ', t)
    return re.sub(r'\s+', ' ', t).strip()[:70]


def _titles_seen():
    try:
        return load(SENT_TITLES, {})
    except Exception:
        return {}


def title_already_sent(title, hours=12):
    """(١/١ — طلب الأب) منع تكرار نفس العنوان حتى لو الرابط اتغير"""
    k = _tkey(title)
    if not k:
        return False
    d = _titles_seen()
    ts = d.get(k)
    if not ts:
        return False
    try:
        when = datetime.datetime.fromisoformat(ts)
        return (datetime.datetime.now().astimezone() - when).total_seconds() < hours * 3600
    except Exception:
        return False


def mark_title_sent(title):
    k = _tkey(title)
    if not k:
        return
    d = _titles_seen()
    d[k] = datetime.datetime.now().astimezone().replace(microsecond=0).isoformat()
    try:
        if len(d) > 800:
            _items = sorted(d.items(), key=lambda x: x[1])[-800:]
            d = dict(_items)
        save(SENT_TITLES, d)
    except Exception:
        pass


def _recent_notices(hours=6):
    out = []
    now = datetime.datetime.now().astimezone()
    for rec in load(PUSHLOG, []):
        if rec.get('skipped') or rec.get('deduped'):
            continue
        try:
            ts = datetime.datetime.fromisoformat(rec['ts'])
        except Exception:
            continue
        if (now - ts).total_seconds() <= hours * 3600:
            out.append(rec)
    return out

# ---------- حماية الأخبار اللينة: الإشعار العاجل لازم يكون فيه حدث صلب ----------
def _nz(t):
    t = re.sub(r'[\u064B-\u0652\u0670\u0640]', '', t or '')
    t = re.sub(r'[\u0623\u0625\u0622]', '\u0627', t).replace('\u0649', '\u064A').replace('\u0629', '\u0647')
    return re.sub(r'\s+', ' ', t).strip()


# واقعات صلبة: لو موجودة، العنوان مش إنساني حتى لو فيه كلمة من قايمة اللين
STRONG_N = ['انفجار', 'تفجير', 'حريق', 'حرائق', 'وفاه', 'توفي', 'مقتل', 'قتل', 'قتيل', 'اصابه',
            'اصابات', 'مصاب', 'زلزال', 'فيضان', 'سيول', 'قصف', 'غاره', 'هجوم', 'استهداف',
            'اعتقال', 'استقاله', 'اقاله', 'افلاس', 'صفقه', 'استحواذ', 'حظر', 'اغلاق', 'تسريح',
            'انهيار', 'استفتاء', 'انتخابات', 'خطف', 'اختطاف', 'اغتيال']

# أفعال/أحداث مقبولة كحدث عاجل (قايمة الوالد + مرادفات مباشرة)
# أفعال تفاوضية/اتفاقية: خبر دبلوماسي بعدّي حتى بدون رقم
DIPLO_N = ['تفاهم', 'محادثات', 'مباحثات', 'وساطه', 'اتفاق مبدئي', 'هدنه', 'وقف اطلاق نار',
           'قمه', 'مبادره', 'قرار اممي', 'مفاوضات', 'تطبيع', 'وسيط']

HARD_N = DIPLO_N + STRONG_N + ['قرار', 'تعيين', 'توقيع', 'اتفاق', 'ارتفاع', 'انخفاض', 'هبوط', 'صعود',
                     'بنسبه', 'اعلان', 'تراجع', 'ارباح', 'خفض', 'رفع', 'زياده', 'غرامه', 'حبس',
                     'حكم', 'الغاء', 'توقف', 'تعطيل', 'تسريب', 'احتجاز', 'ترحيل', 'عقوبات',
                     'رسوم', 'تعريفه', 'تجنيد', 'ضربه', 'غزو', 'انسحاب', 'احتجاج', 'اضراب',
                     'توقف عن', 'ايقاف', 'منع', 'تحذير', 'انقاذ', 'انتشال', 'تسجيل', 'اعتراف']

# علامات الخبر الإنساني/الترفيهي: لو في العنوان ومفيش واقعة صلبة → ميتشحنش
SOFT_N = ['قبل راس', 'يكرم', 'كرم', 'احتفل', 'احتفال', 'احتفاليه', 'صوره', 'صور', 'فيديو',
          'طالب', 'فنان', 'مباراه', 'مباريات', 'هديه', 'زياره تفقديه', 'جوله تفقديه', 'تفقد',
          'تصريح ودي', 'تصريحات وديه', 'مهرجان', 'مسلسل', 'حفله', 'كوميدي', 'طرائف', 'لقطه',
          'بالفيديو', 'بالصور', 'ضحك', 'مرح', 'تهنئه', 'تعازي', 'زياره', 'جوله']

SOFT_RE = re.compile('|'.join(r'(?<!\w)%s(?!\w)' % re.escape(k) for k in SOFT_N))


# (٣١/١٢) نشرات وتحليلات وتوقعات: مش أخبار عاجلة حتى لو فيها كلمة حدث
NEWSLETTER_N = ['نشره', 'تحليل', 'توقعات', 'حصاد', 'ملخص الاسبوع', 'ابرز ما حدث', 'قراءه في',
                'ماذا ينتظر', 'عام سعيد', 'استعدادات العام الجديد', 'مؤشرات العام', 'تقرير اسبوعي',
                'الاسواق الاسبوعيه', 'افتتاحيه', 'المشهد الاقتصادي', 'في سطور', 'بالارقام']


def soft_reason(head, body=''):
    """سبب تخطي الإشعار لو خبر لين، أو '' لو يستاهل يتبعت."""
    h = _nz(head)
    # (٣١/١٢) نشرة/تحليل/توقعات: يتخطى إلا لو فيه واقعة صلبة صريحة
    if not any(k in h for k in STRONG_N) and any(k in h for k in NEWSLETTER_N):
        return 'نشرة/تحليل مش خبر عاجل'
    t = _nz((head or '') + ' ' + (body or ''))
    if not any(k in h for k in STRONG_N):
        m = SOFT_RE.search(h)
        if m:
            return 'خبر لين/إنساني (%s)' % m.group(0)
    if not any(k in t for k in HARD_N) and not _nums(t):
        return 'مفيش فعل حدث ولا رقم'
    return ''


def send_one(sub, payload):
    import sys as _sys
    _sys.path = [p for p in _sys.path if p not in ('', HERE)]   # ملف requests.py المحلي بيغطي مكتبة requests
    from pywebpush import webpush, WebPushException
    claims = {'sub': 'mailto:nabd@example.com'}
    try:
        webpush(subscription_info=sub, data=json.dumps(payload, ensure_ascii=False),
                vapid_private_key=PRIV, vapid_claims=claims, ttl=3600,
                content_encoding='aes128gcm')
        return True, ''
    except WebPushException as e:
        code = getattr(getattr(e, 'response', None), 'status_code', None)
        return False, '%s %s' % (code, str(e)[:120])
    except Exception as e:
        return False, str(e)[:120]


def broadcast(payload, drop_gone=True):
    items = subs()
    if not items:
        print('no subscriptions')
        return 0
    ok = 0
    keep = []
    for sub in items:
        good, err = send_one(sub, payload)
        if good:
            ok += 1
            keep.append(sub)
        else:
            print('fail', err)
            if not (drop_gone and ('410' in err or '404' in err)):
                keep.append(sub)
    if drop_gone:
        save(SUBS, keep)
    print('sent %d/%d' % (ok, len(items)))
    return ok


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
    if args[0] == '--add-enc':
        import base64 as _b64
        from cryptography.hazmat.primitives import serialization, hashes
        from cryptography.hazmat.primitives.asymmetric import padding
        txt = open(args[1], encoding='utf-8').read().strip()
        if txt.startswith('NABD1:'):
            txt = txt[6:]
        key = serialization.load_pem_private_key(
            open(os.path.join(VAULT, 'enroll-private.pem'), 'rb').read(), password=None)
        def _rsa_decrypt(blob):
            return key.decrypt(blob, padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
        payload = _b64.b64decode(txt)
        try:
            env = json.loads(payload.decode('utf-8'))
            if isinstance(env, dict) and 'k' in env and 'd' in env:
                from cryptography.hazmat.primitives.ciphers.aead import AESGCM
                aes_raw = _rsa_decrypt(_b64.b64decode(env['k']))
                raw = AESGCM(aes_raw).decrypt(_b64.b64decode(env['iv']), _b64.b64decode(env['d']), None)
            else:
                raw = payload
        except (ValueError, UnicodeDecodeError):
            raw = _rsa_decrypt(payload)
        sub = json.loads(raw.decode('utf-8'))
        items = subs()
        _old_eps = [x.get('endpoint') for x in items]
        if _old_eps:
            print('SUB: endpoint اتغيّر — القديم %s → الجديد %s' % (_old_eps[0][-24:], (sub.get('endpoint') or '')[-24:]))
        else:
            print('SUB: أول endpoint مسجّل %s' % (sub.get('endpoint') or '')[-24:])
        if any(x.get('endpoint') == sub.get('endpoint') for x in items):
            print('already saved')
            return
        # (٣١/١٢) لو الاشتراك الجديد من PWA مثبّت: اشتراكات المتصفح القديمة بتتشال
        # (١/١ — طلب الأب) اشتراك واحد بس: الجديد بيحل محل أي قديم
        _dropped = len(items)
        items = [sub]
        if _dropped:
            print('SUB: شلت %d اشتراك قديم — سايب واحد بس' % _dropped)
        save(SUBS, items)
        print('decrypted + saved, total', len(items), '| dm=%s | at=%s' % (sub.get('dm'), sub.get('at')))
        return
    if args[0] == '--add':
        sub = json.load(open(args[1], encoding='utf-8'))
        if 'endpoint' not in sub:
            print('bad subscription')
            return
        items = subs()
        if any(s.get('endpoint') == sub['endpoint'] for s in items):
            print('already saved')
            return
        items.append(sub)
        save(SUBS, items)
        print('saved, total', len(items))
        return
    if args[0] == '--list':
        print('subscriptions:', len(subs()))
        return
    if args[0] == '--test':
        n = int(args[1]) if len(args) > 1 and args[1].isdigit() else 1
        import time as _t
        for i in range(1, n + 1):
            t_title = 'نبض — إشعار تجريبي %d' % i
            t_body = 'لو وصلك ده، التنبيهات شغالة ✓ (%d)' % i
            if broadcast({'title': t_title, 'body': t_body,
                          'url': APP, 'tag': 'nabd-test-%d-%d' % (i, int(_t.time()))}):
                log_push(t_title, t_body, APP)
            if i < n:
                _t.sleep(3)
        return
    if args[0] == '--demo':
        import hashlib
        import urllib.parse
        import time as _t
        n = int(args[1]) if len(args) > 1 and args[1].isdigit() else 2
        d = load(os.path.join(HERE, 'news.json'), {})
        picks = [i for i in (d.get('items') or []) if i.get('url') and i.get('title')][:n]
        for it in picks:
            title, body = build_notice(it['title'], it, url=it.get('url') or '')
            tag = 'nabd-' + hashlib.sha1((it['url'] + '|' + str(_t.time())).encode('utf-8')).hexdigest()[:12]
            link = APP + '?a=' + urllib.parse.quote(it['url'], safe='')
            if broadcast({'title': title, 'body': body, 'url': link, 'tag': tag}):
                log_push(title, body, it['url'])
            _t.sleep(3)
        return
    if args[0] == '--breaking':
        import hashlib
        import urllib.parse
        import time as _t
        news = load(os.path.join(HERE, 'news.json'), {})
        _gen = news.get('generated_at') or '?'
        globals()['EDITION_TS'] = _gen
        _age = None
        try:
            _g = datetime.datetime.fromisoformat(_gen)
            _age = (datetime.datetime.now(_g.tzinfo) - _g).total_seconds() / 60.0
        except Exception:
            pass
        print('news.json edition %s | age %s min | items %d' %
              (_gen, ('%.1f' % _age) if _age is not None else '?', len(news.get('items') or [])), flush=True)
        cands = [i for i in (news.get('items') or []) if i.get('breaking') and i.get('url')]
        # (١/١ — طلب الأب) فلتر «حدث كبير» بيطبّق على قايمة العاجل نفسها قبل الإرسال.
        # كان بيبعت «دون تغيير.. سعر الدولار» و«مواعيد مباريات اليوم» كعاجل لأن المصدر علّمها breaking.
        try:
            import notify_policy as _NPF
            _kept = []
            for _i in cands:
                _ti = (_i.get('title') or '').strip()
                if _NPF.urgency(_ti) == 'urgent':
                    _kept.append(_i)
                else:
                    log_push('(مرفوض) ' + _ti[:80],
                             'مش حدث عاجل — رايح أهم الأخبار والموجز الثابت', _i.get('url') or '',
                             skipped_reason='مرفوض — مش حدث عاجل')
            if len(_kept) != len(cands):
                print('فلتر الحدث الكبير: شال %d من %d بند معلّم breaking' % (len(cands) - len(_kept), len(cands)), flush=True)
            cands = _kept
        except Exception as _e:
            print('breaking filter skip:', str(_e)[:60], flush=True)
        # لو فيه بند عاجل من غير خلاصة، شغّل explain_auto مرة واحدة قبل الإرسال
        # (البند اللي مفيش له خلاصة مش بيتبعت، فبدون كده يتأجل للأبد).
        if any(not _one_sentence(i) for i in cands):
            try:
                import subprocess as _sp
                _sp.run(['python3', os.path.join(HERE, 'explain_auto.py')], timeout=90,
                        stdout=_sp.DEVNULL, stderr=_sp.DEVNULL)
                news = load(os.path.join(HERE, 'news.json'), {})
                cands = [i for i in (news.get('items') or []) if i.get('breaking') and i.get('url')]
                print('explain_auto ran: bodies now %d/%d' % (sum(1 for i in cands if _one_sentence(i)), len(cands)), flush=True)
            except Exception as _e:
                print('explain_auto skipped:', str(_e)[:60], flush=True)
        # أول لحظة شفنا فيها كل بند (بالـurl): العمر المحسوب للإشعار = الأصغر بين عمر النشر وعمر المشاهدة،
        # عشان تأخير تصنيفنا إحنا مايقتلش خبر عاجل.
        SEEN = os.path.join(HERE, '.seen.json')
        try:
            _seen = load(SEEN, {})
        except Exception:
            _seen = {}
        _now_iso = datetime.datetime.now().astimezone().replace(microsecond=0).isoformat()
        for _i in (news.get('items') or []):
            _u = _i.get('url') or ''
            if _u and _u not in _seen:
                _seen[_u] = _now_iso
        try:
            save(SEEN, dict(list(_seen.items())[-4000:]))
        except Exception:
            pass
        # الإصدار اللايف هو المرجع: أي بند عاجل في اللايف ومش في النسخة المحلية بيتضاف للمرشحين.
        # (٢٧/١٢ — بند «حافة الانفجار» كان في لايف ٠٤:٣١ ومتبعتش غير ٠٤:٤٧ لأن نسختنا المحلية كانت ٠٣:٤٨.)
        _lv_all = None
        try:
            import urllib.request as _ur2
            _rq2 = _ur2.Request(APP + 'news.json?z=' + str(int(_t.time())),
                                headers={'User-Agent': 'nabd-guard'})
            _lv_all = json.loads(_ur2.urlopen(_rq2, timeout=15).read().decode('utf-8')).get('items') or []
        except Exception as _e2:
            print('live merge skipped:', str(_e2)[:60], flush=True)

        def _age_of(it):
            try:
                _p = datetime.datetime.fromisoformat((it.get('published') or '').replace('Z', '+00:00'))
                return (datetime.datetime.now(_p.tzinfo) - _p).total_seconds() / 60.0
            except Exception:
                return None

        _live_added = []
        if _lv_all:
            _have = set(_canon(_c.get('url') or '') for _c in cands)
            for _x in _lv_all:
                if not (_x.get('breaking') and _x.get('url')):
                    continue
                if _canon(_x['url']) in _have:
                    continue
                _am = _age_of(_x)
                if _am is not None and _am > 45:
                    continue
                cands.append(_x)
                _have.add(_canon(_x['url']))
                _live_added.append((_x.get('url'), _x.get('title') or '', _am))
            for _u, _ti, _am in _live_added:
                print('live-only candidate: age %s min | %s | %s' %
                      (('%.0f' % _am) if _am is not None else '?', _ti[:50], _u), flush=True)

        if '--cands' in args:
            print('CANDIDATES (%d):' % len(cands))
            for i in cands:
                print('  id=%s | published=%s | breaking=%s | %s | %s' %
                      (i.get('id') or '-', i.get('published'), i.get('breaking'),
                       (i.get('source') or '')[:20], (i.get('title') or '')[:60]))
        manual = load(os.path.join(HERE, 'breaking.json'), {})
        pool = {}
        for name in ('news.json', 'archive.json'):
            d = load(os.path.join(HERE, name), {})
            for it in (d.get('items') or []):
                if it.get('url'):
                    pool.setdefault(it['url'].split('#')[0], it)
        for m in (manual.get('items') or []):
            u = (m.get('url') or '').strip()
            if u and u not in [c['url'] for c in cands]:
                it = pool.get(u.split('#')[0])
                if it:
                    cands.append(it)

        sent = load(SENT, [])
        # (١/١ — طلب الأب) قايمة sent كانت بتتحسب «اتبعت» لأي بند اتلمس (تأجيل/تكرار)،
        # فالبند العاجل بيتقفل للأبد. بنفصل: اللي اتبعت فعلاً بس.
        _REAL_SENT = set()
        try:
            for _r in load(PUSHLOG, []):
                if _r.get('skipped') or _r.get('deduped'):
                    continue
                _u = (_r.get('url') or '').split('#')[0]
                if _u:
                    _REAL_SENT.add(_u)
        except Exception:
            pass

        # (٢٩/١٢ م٢ — طلب الأب) البنود اللي اتأجلت (سقف اليوم / سقف الدورة) بترجع للمرشحين
        # طول ما عمرها ≤ ٦٠ دقيقة. قبل كده كانت بتخرج من الإصدار فتضيع خالص.
        try:
            _def_urls = []
            _cutd = datetime.datetime.now().astimezone() - datetime.timedelta(minutes=90)
            for _r in load(PUSHLOG, []):
                if not (_r.get('skipped') or '').startswith('مؤجل'):
                    continue
                try:
                    if datetime.datetime.fromisoformat(_r.get('ts') or '') < _cutd:
                        continue
                except Exception:
                    continue
                if _r.get('url'):
                    _def_urls.append(_r['url'])
            _have2 = set(_canon(_c.get('url') or '') for _c in cands)
            _back = 0
            for _u in dict.fromkeys(_def_urls):
                if _canon(_u) in _have2:
                    continue
                _it2 = pool.get(_u.split('#')[0])
                if not _it2:
                    continue
                _am2 = _age_of(_it2)
                if _am2 is not None and _am2 > 60:
                    continue
                cands.append(_it2)
                _have2.add(_canon(_u))
                _back += 1
            if _back:
                print('deferred back in: %d بند كان متأجل ورجع للمرشحين' % _back, flush=True)
        except Exception as _e:
            print('deferred merge skipped:', str(_e)[:60], flush=True)

        # بند واحد لكل واقعة عبر التابات: نفس الخبر في تابين يتبعت مرة واحدة ويذكر التابين
        _merged = []
        _merged_away = set()
        _dry_pre = '--dry' in args
        for _it in cands:
            _hit = None
            for _m in _merged:
                if _same_story(_m.get('title') or '', _it.get('title') or '', _m.get('url'), _it.get('url')):
                    _hit = _m
                    break
            if _hit is None:
                _it = dict(_it)
                _it['tabs'] = [_it.get('tab')] if _it.get('tab') else []
                _merged.append(_it)
            else:
                _tg = _it.get('tab')
                if _tg and _tg not in _hit['tabs']:
                    _hit['tabs'].append(_tg)
                # كل بند لازم يبقى له سطر: المدمج بيتسجل متخطى بسبب واضح
                _merged_away.add(_it.get('url') or '')
                if not _dry_pre:
                    log_push('(متخطى) ' + (_it.get('title') or '')[:80],
                             'متخطى: نفس واقعة بند تاني في نفس الدورة (اتدمج في: %s)' % ((_hit.get('title') or '')[:60]),
                             _it.get('url') or '', skipped_reason='مدمج — نفس الواقعة')
        cands = _merged
        # قاعدة الأب: أي بند عاجل في اللايف عمره < ٤٥ دقيقة وبرّه قايمة المرشحين لازم يتكتب له سبب واحد.
        if _lv_all:
            _cset = set(_canon(_c.get('url') or '') for _c in cands)
            for _x in _lv_all:
                if not (_x.get('breaking') and _x.get('url')):
                    continue
                if _canon(_x['url']) in _cset:
                    continue
                _am = _age_of(_x)
                if _am is None or _am > 45:
                    continue
                log_push('(متخطى) ' + (_x.get('title') or '')[:80],
                         'متخطى: في اللايف وعمره %.0f دقيقة وبرّه قائمة المرشحين — السبب: نسختنا المحلية أقدم من اللايف' % _am,
                         _x.get('url') or '', skipped_reason='مش مرشح')
        JUNK = re.compile(r'جدول ترتيب|مواعيد مباريات|تحديث يومي|تحديث لحظي|نتائج الجولة|ترتيب الهدافين')
        recent = _recent_notices(24)
        # تحقق أخير: أي بند هيتبعت لازم يكون موجود في إصدار اللايف بمصدر ولينك حقيقي.
        # (٢٦/١٢ — بند اختبار بلينك وهمي عدّى لبعت إشعار.)
        _live_urls = {}
        try:
            if _lv_all is None:
                import urllib.request as _ur
                import time as _tt
                _rq = _ur.Request(APP + 'news.json?z=' + str(int(_tt.time())),
                                  headers={'User-Agent': 'nabd-guard'})
                _lv = json.loads(_ur.urlopen(_rq, timeout=15).read().decode('utf-8'))
                _lv_items = _lv.get('items') or []
            else:
                _lv_items = _lv_all
            for _x in _lv_items:
                _u = (_x.get('url') or '').strip()
                if _u:
                    _live_urls[_u] = (_x.get('source') or '').strip()
            print('live check: %d بند في إصدار اللايف' % len(_live_urls), flush=True)
        except Exception as _e:
            print('live check skipped:', str(_e)[:60], flush=True)
        # الإصدار المحلي (مسحوب من اللايف بـsync_from_repo) بيكمل التحقق:
        # صفحات GitHub بتتأخر دقايق في النشر، فبند جديد بيبان في الملف المحلي قبل اللينك.
        _local_urls = {}
        _sync_ok = False
        try:
            _sa = datetime.datetime.fromisoformat(
                open(os.path.join(HERE, '.synced_at'), encoding='utf-8').read().strip())
            _sync_ok = (datetime.datetime.now().astimezone() - _sa).total_seconds() < 20 * 60
        except Exception:
            _sync_ok = False
        if not _sync_ok:
            print('local edition not trusted (no recent sync)', flush=True)
        try:
            for _x in ([] if not _sync_ok else (load(os.path.join(HERE, 'news.json'), {}) or {}).get('items') or []):
                _u = (_x.get('url') or '').strip()
                if _u:
                    _local_urls[_u] = (_x.get('source') or '').strip()
        except Exception:
            pass

        DRY = '--dry' in args
        # حاجز أمان: أي نسخة من الملف برّه مجلد اللايف ممنوع تبعت إشعارات.
        # (٢٦/١٢ — نسخة اختبار في /tmp بعتت إشعار وهمي للمشتركين بالغلط.)
        _LIVE_DIR = '/downloads/egynews'
        if os.path.realpath(HERE) != os.path.realpath(_LIVE_DIR):
            if not DRY:
                print('SAFEGUARD: نسخة مش في مجلد اللايف (%s) — الإرسال متوقف، شغال dry.' % HERE, flush=True)
            DRY = True
        sent_now, skipped, deduped = 0, 0, 0
        _CYCLE_T0 = datetime.datetime.now().astimezone().replace(microsecond=0).isoformat()
        _normal_sent = 0
        _urgent_sent = 0
        _deferred = 0
        chosen = []          # (rank, title, body, url, item) — واحد لكل واقعة في الدورة دي
        MAX_BREAK_AGE_MIN = 7 * 24 * 60   # (٢٩/١٢ — قرار الأب) الحد هو الأسبوع اللي إيهاب طلبه، مش ٣ ساعات
        URGENT_AGE_MIN = 60          # فوق كده ميبقاش «عاجل»، يبقى خبر عادي
        NORMAL_CAP = 3               # أقصى عدد «خبر عادي» في الدورة الواحدة
        CYCLE_CAP = 3                # (٢٩/١٢) أقصى عدد إشعارات في الدورة — مش ضرب نار
        DAILY_CAP = 40               # (٢٩/١٢ م٢ — طلب إيهاب) السقف ٣٠ مش ١٥
        # (٣١/١٢ — قرار الأب) العاجل: ١ في الساعة و٨ في اليوم بالكتير. مش بيتحايل عليه.
        BRK_DAILY_CAP = 12
        BRK_HOURLY_CAP = 1
        # كام إشعار اتبعت فعليًا في آخر ٢٤ ساعة؟ (السطور المعلّمة skipped/deduped مش إرسال)
        _sent_24h = 0
        try:
            _cut = datetime.datetime.now().astimezone() - datetime.timedelta(hours=24)
            for _r in load(PUSHLOG, []):
                if _r.get('skipped') or _r.get('deduped'):
                    continue
                try:
                    if datetime.datetime.fromisoformat(_r.get('ts', '')) >= _cut:
                        _sent_24h += 1
                except Exception:
                    pass
        except Exception:
            _sent_24h = 0
        # (٣١/١٢ — طلب الأب) كام «عاجل» اتبعت النهاردة؟ السقف ١٠.
        # (٣١/١٢ — طلب الأب) عدّاد دائم: pushlog بيتقص عند ٦٠٠ سطر فالعدّاد كان بينزل لوحده.
        _BRKCOUNT = os.path.join(HERE, '.brk_count.json')
        _brk_today = 0
        _brk_hour = 0
        _blocked_cap = 0
        # (٣١/١٢ — طلب الأب) ساعات هدوء: ممنوع push من ٢٣:٠٠ لـ٠٧:٠٠
        try:
            import notify_policy as _NP
            _quiet = _NP.quiet_hours()
        except Exception:
            _NP = None
            _quiet = False
        try:
            _today = datetime.datetime.now().astimezone().date().isoformat()
            for _r in load(PUSHLOG, []):
                if _r.get('skipped') or _r.get('deduped'):
                    continue
                # (٣١/١٢) كل سطور pushlog النهاردة = إرسالات من دورة العاجل (المواعيد المجدولة
                # بتسجل في .daily_log مش هنا)، فالسقف بيتحسب على الكل — مش على العنوان بس.
                if (_r.get('ts') or '').startswith(_today):
                    _brk_today += 1
                    try:
                        if (datetime.datetime.now().astimezone()
                                - datetime.datetime.fromisoformat(_r.get('ts'))).total_seconds() < 3600:
                            _brk_hour += 1
                    except Exception:
                        pass
        except Exception:
            _brk_today = 0
        try:
            _bc = json.load(open(_BRKCOUNT, encoding='utf-8'))
            if (_bc.get('date') or '') == datetime.date.today().isoformat():
                _brk_today = max(_brk_today, int(_bc.get('n') or 0))
        except Exception:
            pass
        _processed = set(_merged_away)
        for it in cands:
            url = it['url']
            _processed.add(url)
            head = (it.get('title') or '').strip()
            if not head:
                skipped += 1
                if not DRY:
                    log_push('(متخطى) بند بدون عنوان', 'متخطى: عنوان فاضي', url, skipped_reason='عنوان فاضي')
                continue
            # خبر أقدم من ٤٥ دقيقة ما ينفعش «عاجل» — بيفضل خبر عادي في التطبيق
            try:
                _pub = datetime.datetime.fromisoformat((it.get('published') or '').replace('Z', '+00:00'))
                _now = datetime.datetime.now(_pub.tzinfo) if _pub.tzinfo else datetime.datetime.now()
                _age = (_now - _pub).total_seconds() / 60.0
            except Exception:
                _age = None
            _age_pub = _age
            _age_seen = None
            try:
                _fs = _seen.get(url)
                if _fs:
                    _fd = datetime.datetime.fromisoformat(_fs)
                    _age_seen = (datetime.datetime.now(_fd.tzinfo) - _fd).total_seconds() / 60.0
            except Exception:
                _age_seen = None
            if _age_seen is not None and (_age is None or _age_seen < _age):
                _age = _age_seen          # القرار يتأثر بعمر الخبر الحقيقي أو تأخير تصنيفنا — الأقرب منهما
            if _age_pub is not None and _age_pub > MAX_BREAK_AGE_MIN:
                skipped += 1
                if DRY:
                    print('  OLD |', it.get('source'), '|', head[:60], '| عمره %.0f دقيقة' % _age_pub)
                else:
                    log_push('(متخطى) ' + head[:80], 'متخطى: خبر أقدم من %d دقيقة (%.0f)' % (MAX_BREAK_AGE_MIN, _age_pub), url,
                             skipped_reason='أقدم من حد العجلة')
                continue
            # العاجل بجد: عمره من النشر ≤ 60 دقيقة. اللي دخل عندنا متأخر بيتبعت «خبر» مش «عاجل»
            _urgent = _age_pub is None or _age_pub <= URGENT_AGE_MIN
            # (٣٠/١٢ — طلب الأب) بند breaking مبيتسجّنش «خبر عادي» لما يكبر عن ٦٠ دقيقة:
            # كان بيتحوّل لخبر عادي ويتزنق ورا سقف الخبر العادي، فوصلت إشعارات بعد ٧٣ و٢٠٠ دقيقة.
            if (not _urgent) and _normal_sent >= NORMAL_CAP and not it.get('breaking'):
                skipped += 1
                if DRY:
                    print('  NORMALCAP |', it.get('source'), '|', head[:60])
                else:
                    _deferred += 1
                    log_push('(مؤجل) ' + head[:80], 'اتأجل: فوق سقف الخبر العادي في الدورة (%d)' % NORMAL_CAP, url,
                             skipped_reason='مؤجل — سقف الخبر العادي')
                continue
            if url in sent and (url.split('#')[0] in _REAL_SENT):
                skipped += 1
                if DRY:
                    print('  HANDLED |', it.get('source'), '|', head[:60], '| سبق التعامل مع البند')
                else:
                    # نكتب السطر مرة واحدة بس — مش كل دورة (كان بيعمل ٣ سطور كل ٧ دقايق)
                    HANDLED = os.path.join(HERE, '.handled_logged.json')
                    try:
                        _hl = load(HANDLED, {})
                    except Exception:
                        _hl = {}
                    _last = _hl.get(url)
                    _fresh = True
                    if _last:
                        try:
                            _fresh = (datetime.datetime.now().astimezone() -
                                      datetime.datetime.fromisoformat(_last)).total_seconds() > 6 * 3600
                        except Exception:
                            _fresh = True
                    if _fresh:
                        log_push('(متخطى) ' + head[:80], 'متخطى: البند اتعالج في دورة سابقة', url,
                                 skipped_reason='سبق التعامل مع البند')
                    else:
                        _REASON_COUNTS['سبق التعامل (متكرر)'] = _REASON_COUNTS.get('سبق التعامل (متكرر)', 0) + 1
                        _hl[url] = datetime.datetime.now().astimezone().replace(microsecond=0).isoformat()
                        try:
                            save(HANDLED, dict(list(_hl.items())[-2000:]))
                        except Exception:
                            pass
                continue
            if JUNK.search(head):
                skipped += 1
                if not DRY:
                    log_push('(متخطى) ' + head[:80], 'متخطى: صفحة جداول/مواعيد مش خبر عاجل', url,
                             skipped_reason='صفحة جداول مش خبر')
                pass  # (١/١) مش إرسال حقيقي — مبيتسجلش في sent
                continue
            sreason = soft_reason(head, it.get('summary') or it.get('khulasa') or '')
            if sreason:
                skipped += 1
                if DRY:
                    print('  SKIP |', it.get('source'), '|', head[:60], '|', sreason)
                else:
                    log_push('(متخطى) ' + head[:80], 'متخطى: ' + sreason, url, skipped_reason=sreason)
                pass  # (١/١) مش إرسال حقيقي — مبيتسجلش في sent
                continue
            title, body = build_notice(head, it, url=url, urgent=_urgent)
            if not body:
                skipped += 1
                if DRY:
                    print('  NOBODY |', it.get('source'), '|', head[:60])
                else:
                    log_push('(متخطى) ' + head[:80], 'متخطى: مفيش جسم حقيقي للإشعار', url,
                             skipped_reason='مفيش جسم حقيقي')
                # مبنضيفهوش لـsent: ممكن الجسم يتوفر في دورة جاية، والقرار مش نهائي
                continue
            text = title + ' ' + body
            # 1) نفس الواقعة اتبعتت في آخر 6 ساعات؟ (تشابه 60% أو نفس بصمة الحدث)
            _refs = []
            for rec in recent:
                try:
                    _ts = datetime.datetime.fromisoformat(rec.get('ts', ''))
                except Exception:
                    _ts = None
                _refs.append((rec.get('title', ''), rec.get('body', ''), _ts, rec.get('url', '')))
            action, why = _is_dup(title, body, _refs, url=url)
            if title_already_sent(title):
                deduped += 1
                if not DRY:
                    log_push('(مكرر) ' + head[:80], 'اتمنع: نفس العنوان اتبعت قبل كده (آخر ١٢ ساعة)',
                             url, deduped='نفس العنوان — مبعوت قبل كده')
                sent.append(url)
                continue
            if action == 'dup':
                deduped += 1
                if not DRY:
                    log_push('(مكرر) ' + head[:80], 'اتمنع: ' + why, url, deduped='نفس الواقعة — ' + why)
                if DRY:
                    print('  DEDUP |', it.get('source'), '|', head[:60], '|', why)
                pass  # (١/١) مش إرسال حقيقي — مبيتسجلش في sent
                continue
            if action == 'update':
                _w = why[8:] if why.startswith('تحديث ') else why
                body = 'تحديث — ' + _w + '\n' + body
                text = title + ' ' + body
            # 2) توأم في نفس الدورة: نفس الخبر من مصدرين، نفس التاب، تشابه ≥ ٦٥٪ أو نفس الرابط.
            #    واحد بس يتبعت (الأعلى ترتيب مصدر)، والتاني يتسجل «توأم في نفس الدورة» بمرجع للأول.
            #    تابين مختلفين = مش توأم: نفس الخبر لازم يفضل يظهر في تاب مصر وتاب عالم.
            twin = None
            _tw = ''
            _tab = it.get('tab')
            for c in chosen:
                _ctab = (c[4] or {}).get('tab') if len(c) > 4 else None
                if _tab and _ctab and _tab != _ctab:
                    continue
                _same_url = bool(url and len(c) > 3 and c[3] and _canon(c[3]) == _canon(url))
                _sim = _title_sim(title, c[1] or '')
                # كلمات مميزة مشتركة: نفس الواقعة بصياغة مختلفة (تعزي/تعازي، فيضانات/الفيضانات)
                _shared = len(_keys(title) & _keys(c[1] or ''))
                if _same_url or _sim >= 0.65 or _shared >= 4:
                    twin = c
                    _tw = ('نفس الرابط' if _same_url else
                           ('تشابه %d%% في العنوان' % int(_sim * 100) if _sim >= 0.65 else
                            '%d كلمات مميزة مشتركة' % _shared))
                    break
            rank = _src_rank(it.get('source'))
            if twin:
                deduped += 1
                if rank < twin[0]:
                    chosen.remove(twin)
                    pass  # (١/١) مش إرسال حقيقي — مبيتسجلش في sent
                    if DRY: print('  TWIN |', twin[4].get('source'), '|', twin[1][:60], '|', _tw, '— الأعلى ترتيب اتبعت')
                    else: log_push('(توأم) ' + (twin[1] or '')[:80],
                                   'توأم في نفس الدورة — %s؛ اتساب الأعلى ترتيب: «%s»' % (_tw, (title or '')[:50]),
                                   twin[3], deduped='توأم في نفس الدورة')
                else:
                    if DRY: print('  TWIN |', it.get('source'), '|', head[:60], '|', _tw)
                    else: log_push('(توأم) ' + head[:80],
                                   'توأم في نفس الدورة — %s (المرجع: «%s»)' % (_tw, (twin[1] or '')[:50]),
                                   url, deduped='توأم في نفس الدورة')
                    continue
            chosen.append((rank, title, body, url, it))

        # (١/١ — طلب الأب) الترتيب: التصنيف الأول — الحدث الكبير قبل أي حاجة، وبعده ترتيب المصدر
        def _head_of(x):
            # عنوان البند الأصلي (مش نص الإشعار) — التصنيف والخطورة بيتحسبوا عليه
            try:
                _t0 = ((x[4] or {}).get('title') or '').strip()
            except Exception:
                _t0 = ''
            return _t0 or (x[1] or '')
        def _urg_first(x):
            try:
                import notify_policy as _NPu
                return 0 if _NPu.urgency(_head_of(x)) == 'urgent' else 1
            except Exception:
                return 1
        def _sev(x):
            try:
                import notify_policy as _NPu2
                return _NPu2.severity(_head_of(x))
            except Exception:
                return 4
        # (١/١ — طلب الأب) الترتيب: التصنيف، وبعده الخطورة (منشآت نفطية > ضربات بسقوط ضحايا >
        # زلزال > قرار مركزي > الباقي)، وبعده ترتيب المصدر
        chosen.sort(key=lambda x: (_urg_first(x), _sev(x), x[0]))
        # (١/١ — طلب الأب) البند اللي عدّى ٦ ساعات في الطابور يسقط من الإرسال ويكمّل في التطبيق
        _dropped_old = 0
        try:
            _cut6 = datetime.datetime.now().astimezone() - datetime.timedelta(hours=6)
            _keepc = []
            for _c in chosen:
                try:
                    _pp = datetime.datetime.fromisoformat(((_c[4] or {}).get('published') or '').replace('Z', '+00:00'))
                except Exception:
                    _pp = None
                if _pp and _pp.astimezone() < _cut6:
                    _dropped_old += 1
                    if not DRY:
                        log_push('(سقط) ' + (_c[1] or '')[:80], 'سقط — تعدى 6 ساعات في الطابور',
                                 _c[3] or '', skipped_reason='سقط — تعدى 6 ساعات')
                    continue
                _keepc.append(_c)
            chosen = _keepc
        except Exception as _e:
            print('drop-old skip', str(_e)[:50], flush=True)
        if DRY:
            print('DRY RUN — هيتبعت %d من %d مرشح (اتمنع %d)' % (len(chosen[:CYCLE_CAP]), len(cands), deduped))
            for rank, title, body, url, it in chosen[:CYCLE_CAP]:
                _bad = ''
                _src_live = _live_urls.get(url)
                _src_local = _local_urls.get(url)
                if _live_urls or _local_urls:
                    # (١/١ — طلب الأب) اللايف هو الحقيقة: بند موجود في اللايف بس ميتشالش
                    if _src_live is None and _src_local is None and not _live_urls:
                        _bad = 'مش في إصدار اللايف ولا المحلي'
                    elif not ((_src_live or '').strip() or (_src_local or '').strip()):
                        _bad = 'من غير مصدر'
                elif not (it.get('source') or '').strip():
                    _bad = 'من غير مصدر'
                if not re.match(r'^https?://[^\s]+\.[^\s]+', url or ''):
                    _bad = 'لينك مش صالح'
                if _bad:
                    print('  REFUSE |', it.get('source'), '|', title[:60], '|', _bad)
                    continue
                print('  SEND |', it.get('source'), '|', title[:70])
                print('       |', body[:110])
            return
        for rank, title, body, url, it in chosen[CYCLE_CAP:]:
            _deferred += 1
            log_push('(مؤجل) ' + title[:80], 'اتأجل للدورة الجاية: ترتيب المصدر %d خارج أول %d' % (rank, CYCLE_CAP), url,
                     skipped_reason='مؤجل — خارج أول ٣ (ترتيب المصدر %d)' % CYCLE_CAP)
        try:
            print('TOP3: ' + ' · '.join('%s[sev%d]' % (((_c[4] or {}).get('title') or '')[:34], _sev(_c)) for _c in chosen[:CYCLE_CAP]), flush=True)
        except Exception:
            pass
        for rank, title, body, url, it in chosen[:CYCLE_CAP]:
            # (١/١ — عيب حقيقي) head كان بيفضل بقيمة آخر مرشح من الحلقة السابقة،
            # فالتصنيف كان بيتحسب على عنوان تاني خالص — عشان كده كل حاجة كانت بتترفض.
            head = ((it or {}).get('title') or title or '').strip()
            # ممنوع إرسال بند مش في إصدار اللايف، أو من غير مصدر حقيقي، أو بلينك وهمي
            _bad = ''
            _src_live = _live_urls.get(url)
            _src_local = _local_urls.get(url)
            if _live_urls or _local_urls:
                if _src_live is None and _src_local is None:
                    _bad = 'مش في إصدار اللايف ولا المحلي'
                elif not ((_src_live or '').strip() or (_src_local or '').strip()):
                    _bad = 'من غير مصدر'
            elif not (it.get('source') or '').strip():
                _bad = 'من غير مصدر'
            if not re.match(r'^https?://[^\s]+\.[^\s]+', url or ''):
                _bad = 'لينك مش صالح'
            if _bad:
                print('  REFUSE |', it.get('source'), '|', title[:60], '|', _bad, flush=True)
                log_push('(مرفوض) ' + title[:80], 'مرفوض: ' + _bad, url, skipped_reason='مرفوض — ' + _bad)
                continue
            # (٢٩/١٢ م٢ — طلب إيهاب) بند breaking بيعدّي السقف اليومي: حالات نادرة
            # ومش هي اللي بتبوّظ الإشعارات. سقف الدورة (٣) لسه شغال.
            if (not it.get('breaking')) and _sent_24h + sent_now >= DAILY_CAP:
                _deferred += 1
                log_push('(مؤجل) ' + title[:80], 'اتأجل: سقف اليوم (%d إشعار في ٢٤ ساعة)' % DAILY_CAP, url,
                         skipped_reason='مؤجل — سقف اليوم')
                continue
            # (٣١/١٢ — قرار الأب) العاجل = حدث كبير بس. أي بند مش «حدث» بيروح أهم الأخبار
            # والموجز الثابت، مش push.
            # (١/١ — طلب الأب) القاعدة بقت على الحدث نفسه: العنوان + الملخص
            _body = (it.get('summary') or it.get('details') or '')
            if _NP is not None and _NP.urgency(head, _body) != 'urgent':
                log_push('(مرفوض) ' + title[:80],
                         'مش حدث عاجل — رايح أهم الأخبار والموجز الثابت', url,
                         skipped_reason='مرفوض — مش حدث عاجل')
                continue
            if _quiet:
                log_push('(مؤجل) ' + title[:80],
                         'ساعات هدوء ٢٣:٠٠–٠٧:٠٠ — هيتجمع لأول موعد بعد ٧ص', url,
                         skipped_reason='محجوب — ساعات هدوء')
                continue
            # (٣١/١٢ — طلب الأب) سقف العاجل ١٠/يوم: فوق كده مبيتبعتش — بيروح أهم الأخبار والمواعيد المجدولة
            if (_brk_hour + sent_now) >= BRK_HOURLY_CAP:
                _blocked_cap += 1
                log_push('(محجوب) ' + title[:80],
                         'محجوب: سقف الساعة (%d عاجل/ساعة) — بيروح أهم الأخبار والمواعيد المجدولة' % BRK_HOURLY_CAP,
                         url, skipped_reason='محجوب — سقف الساعة')
                continue
            if _brk_today >= BRK_DAILY_CAP:
                _blocked_cap += 1
                log_push('(محجوب) ' + title[:80],
                         'محجوب: سقف اليوم (%d عاجل/يوم) — بيروح أهم الأخبار والمواعيد المجدولة' % BRK_DAILY_CAP,
                         url, skipped_reason='محجوب — سقف اليوم')
                continue
            tag = 'nabd-' + hashlib.sha1((url + '|' + str(_t.time())).encode('utf-8')).hexdigest()[:12]
            link = APP + '?a=' + urllib.parse.quote(url, safe='')
            _ok = broadcast({'title': title[:120], 'body': body[:220], 'url': link, 'tag': tag})
            # (١/١ — طلب الأب) دليل الإرسال: رد آبل لكل بند
            print('APPLE: %s | subs_accepted=%d | %s | %s' % (
                'accepted' if _ok else 'rejected', _ok,
                datetime.datetime.now().astimezone().replace(microsecond=0).isoformat(), title[:70]), flush=True)
            if _ok:
                log_push(title, body, url)
                try:
                    mark_title_sent(title)
                except Exception:
                    pass
                # (١/١) تسجيل فوري: كان الحفظ في آخر الفرع، ولو الدورة اتقطعت البند يتبعت تاني
                try:
                    if url not in sent:
                        sent.append(url)
                    save(SENT, sent[-800:])
                    _REAL_SENT.add(url.split('#')[0])
                except Exception as _es:
                    print('sent save skip', str(_es)[:40], flush=True)
                sent_now += 1
                try:
                    _n0 = _brk_today + sent_now
                    json.dump({'date': datetime.date.today().isoformat(), 'n': _n0,
                               'last': datetime.datetime.now().astimezone().replace(microsecond=0).isoformat()},
                              open(_BRKCOUNT, 'w', encoding='utf-8'), ensure_ascii=False)
                except Exception:
                    pass
                if title.startswith('عاجل:'):
                    _urgent_sent += 1
                else:
                    _normal_sent += 1
                sent.append(url)
            else:
                log_push('(فشل إرسال) ' + title[:80], 'فشل الإرسال — هيتعاد في الدورة الجاية', url,
                         skipped_reason='فشل الإرسال')
        save(SENT, sent[-800:])
        print('breaking sent %d | deduped %d | skipped %d | candidates %d' % (sent_now, deduped, skipped, len(cands)))
        print('breaking candidates %d → sent %d (سقف %d/ساعة · %d/يوم) · محجوب بالسقف %d · النهاردة قبل الدورة %d · آخر ساعة %d'
              % (len(cands), sent_now, BRK_HOURLY_CAP, BRK_DAILY_CAP, _blocked_cap, _brk_today, _brk_hour), flush=True)
        # (٢٩/١٢ — طلب الأب) سطر واحد: SENT مقابل المتخطي وأسباب الشطب
        try:
            _reasons = dict(_REASON_COUNTS)
            _sum = sum(_reasons.values())
            if skipped > _sum:
                _reasons['أخرى (سطرها متكتم)'] = skipped - _sum
            _rs = ' · '.join('%s=%d' % (k, v) for k, v in sorted(_reasons.items(), key=lambda x: -x[1])) or 'لا شيء'
            print('SKIPREASONS sent=%d skipped=%d deduped=%d | %s' % (sent_now, skipped, deduped, _rs), flush=True)
        except Exception as _e:
            print('SKIPREASONS fail', str(_e)[:60], flush=True)
        # (٣٠/١٢ — طلب الأب) سجل إصدارات: كل إصدار بنسجّل فيه بنود breaking بتاعته،
        # عشان التدقيق يبص على «أي بند كان breaking في أي إصدار النهاردة» مش الإصدار الحالي بس.
        try:
            _EDL = os.path.join(HERE, '.editions_log.jsonl')
            _ed_ts = EDITION_TS
            _seen_ed = set()
            if os.path.exists(_EDL):
                with open(_EDL, encoding='utf-8') as _f:
                    for _ln in _f.readlines()[-400:]:
                        try:
                            _d = json.loads(_ln)
                        except Exception:
                            continue
                        if _d.get('edition') == _ed_ts:
                            for _b in (_d.get('breaking') or []):
                                _seen_ed.add(_b.get('url') or '')
            _new_brk = [{'url': _x.get('url') or '', 'title': _x.get('title') or '',
                         'published': _x.get('published') or ''}
                        for _x in (news.get('items') or [])
                        if _x.get('breaking') and _x.get('url') and _x.get('url') not in _seen_ed]
            if _new_brk:
                with open(_EDL, 'a', encoding='utf-8') as _f:
                    _f.write(json.dumps({'edition': _ed_ts,
                                         'logged_at': datetime.datetime.now().astimezone().replace(microsecond=0).isoformat(),
                                         'breaking': _new_brk}, ensure_ascii=False) + '\n')
        except Exception as _e:
            print('editions log skipped:', str(_e)[:60], flush=True)

        # (٢٩/١٢ م٢ — طلب الأب) تغطية كاملة: أي بند عاجل موجود في الإصدار (المحلي أو اللايف
        # أو الأرشيف) ومفيش له سطر خالص في pushlog، يتكتب له سطر «مرصود» مرة واحدة.
        # كده مفيش خبر عاجل يختفي من غير أثر، حتى لو دخل الإصدار بعد آخر دورة.
        try:
            _cover = {}
            _cut7 = datetime.datetime.now().astimezone() - datetime.timedelta(days=7)
            # كل إصدار النهاردة من السجل — حتى لو البند خرج بعدها أو اتشال منه flag الـbreaking
            try:
                _EDL2 = os.path.join(HERE, '.editions_log.jsonl')
                if os.path.exists(_EDL2):
                    with open(_EDL2, encoding='utf-8') as _f2:
                        for _ln2 in _f2.readlines()[-600:]:
                            try:
                                _d2 = json.loads(_ln2)
                            except Exception:
                                continue
                            for _b2 in (_d2.get('breaking') or []):
                                if _b2.get('url'):
                                    _cover.setdefault(_b2['url'], {'url': _b2['url'],
                                                                   'title': _b2.get('title') or '',
                                                                   'published': _b2.get('published') or ''})
            except Exception:
                pass
            for _nm in ('news.json', 'archive.json'):
                _dd = load(os.path.join(HERE, _nm), {})
                for _x in (_dd.get('items') or []):
                    if not (_x.get('breaking') and _x.get('url')):
                        continue
                    try:
                        _p = datetime.datetime.fromisoformat((_x.get('published') or '').replace('Z', '+00:00'))
                    except Exception:
                        continue
                    if _p.astimezone() < _cut7:
                        continue
                    _cover.setdefault(_x['url'], _x)
            for _x in (_lv_all or []):
                if _x.get('breaking') and _x.get('url'):
                    _cover.setdefault(_x['url'], _x)
            _rows0 = load(PUSHLOG, [])
            _logged = {(_r.get('url') or '') for _r in _rows0}
            _new = []
            for _u, _x in _cover.items():
                if _u in _logged:
                    continue
                # (٣١/١٢ — طلب الأب) سطر واحد بسبب واحد واضح، ممنوع «مرصود» من غير سبب
                if _quiet:
                    _why1 = 'محجوب — ساعات هدوء'
                elif _brk_today >= BRK_DAILY_CAP:
                    _why1 = 'محجوب — سقف اليوم (%d)' % BRK_DAILY_CAP
                elif _brk_hour >= BRK_HOURLY_CAP:
                    _why1 = 'محجوب — سقف الساعة (%d)' % BRK_HOURLY_CAP
                else:
                    # (١/١ — طلب الأب) السطر ده لازم يقول الحقيقة: التصنيف بيتشغّل على العنوان
                    # بدل ما نكتب «مرفوض» على أي بند مالوش سطر.
                    try:
                        import notify_policy as _NPc
                        if _NPc.urgency(_x.get('title') or '') == 'urgent':
                            _why1 = 'عاجل — محدش وصله في الدورة (اتأجل)'
                        else:
                            _why1 = 'مرفوض — مش حدث عاجل'
                    except Exception:
                        _why1 = 'مرفوض — مش حدث عاجل'
                _new.append({'ts': datetime.datetime.now().astimezone().replace(microsecond=0).isoformat(),
                             'ed': EDITION_TS,
                             'title': (_x.get('title') or '')[:80],
                             'body': _why1,
                             'url': _u, 'skipped': _why1})
                _REASON_COUNTS[_why1] = _REASON_COUNTS.get(_why1, 0) + 1
            if _new:
                save(PUSHLOG, (_rows0 + _new)[-600:])
                try:
                    import subprocess as _sp2
                    _sp2.run(['python3', '/downloads/push_repo.py', 'pushlog.json'],
                             cwd='/tmp', check=False, capture_output=True, timeout=60)
                except Exception:
                    pass
                print('COVERAGE: %d بند عاجل كان من غير سطر — اتكتب له سبب واضح' % len(_new), flush=True)
        except Exception as _e:
            print('COVERAGE fail', str(_e)[:60], flush=True)
        # قاعدة الأب (٢٨/١٢ ١:٥٩ص): كل بند عاجل في الإصدار لازم سطر.
        _ed_breaking = [i for i in (news.get('items') or []) if i.get('breaking') and i.get('url')]
        _unproc = [i for i in _ed_breaking if (i.get('url') or '') not in _processed]
        if _unproc and not DRY:
            for _i in _unproc:
                log_push('(مؤجل) ' + (_i.get('title') or '')[:80],
                         'اتأجل: الإصدار نزل بعد آخر دورة بوش — بيتعالج في الدورة الجاية',
                         _i.get('url') or '', skipped_reason='مؤجل — الإصدار أحدث من الدورة')
            print('urgent queued for next pass: %d' % len(_unproc), flush=True)
        # تدقيق: كل بند breaking في نفس الإصدار لازم يبقى له سطر في pushlog
        try:
            _log = load(PUSHLOG, [])
            _urls = {(r.get('url') or '') for r in _log}
            _norm = lambda t: re.sub(r'[^\u0600-\u06FFA-Za-z0-9]', '', t or '')
            _titles = [_norm(r.get('title')) for r in _log]
            _miss = []
            for _i in cands:
                _u = _i.get('url') or ''
                if _u in _urls:
                    continue
                _h = _norm(_i.get('title'))[:30]
                if _h and any(_h in t for t in _titles):
                    continue
                _miss.append(_i)
            # عدّاد urgent_late: بند breaking عدّى عليه أكتر من ٦٠ دقيقة من غير إشعار
            _urgent_late = 0
            try:
                # أي سطر في اللوج = البند اتقرر فيه (اتبعت أو اتلغي أو اتأجل بسبب).
                # العداد بيهمه بس البند اللي مالوش أي سطر — ده اللي ضاع فعلًا.
                _sent_urls = {(r.get('url') or '') for r in load(PUSHLOG, [])}
                _now2 = datetime.datetime.now().astimezone()
                for _i in cands:
                    if not _i.get('breaking'):
                        continue
                    if (_i.get('url') or '') in _sent_urls:
                        continue
                    try:
                        _p = datetime.datetime.fromisoformat(_i.get('published') or '')
                    except Exception:
                        continue
                    _age_min = (_now2 - _p).total_seconds() / 60.0
                    # ٦٠–١٨٠ دقيقة = لسه في نافذة الإرسال ومع ذلك مفيش إشعار = عيب حقيقي.
                    # أقدم من ١٨٠ = قاعدة السن، مش عيب.
                    if 60 < _age_min <= 180:
                        _urgent_late += 1
            except Exception:
                pass
            _log2 = load(PUSHLOG, [])
            _u2 = {(r.get('url') or '') for r in _log2}
            _t2 = [_norm(r.get('title')) for r in _log2]
            _unlogged = 0
            for _i in _ed_breaking:
                _uu = _i.get('url') or ''
                if _uu in _u2:
                    continue
                _hh = _norm(_i.get('title'))[:30]
                if _hh and any(_hh in t for t in _t2):
                    continue
                _unlogged += 1
            _cap_blocked = sum(v for k, v in _REASON_COUNTS.items() if k.startswith('محجوب — سقف'))
            _rejected = sum(v for k, v in _REASON_COUNTS.items() if k.startswith('مرفوض'))
            # (١/١ — طلب الأب) سطر واحد بالعربي: شاف/مرشح/بعت/معلق/سقط
            _urgent_cands = 0
            try:
                import notify_policy as _NPs
                _urgent_cands = sum(1 for _c in cands if _NPs.urgency(_c.get('title') or '') == 'urgent')
            except Exception:
                _urgent_cands = len(cands)
            _pending = max(0, _urgent_cands - sent_now)
            print('عاجل: شاف %d · مرشح %d · بعت %d · معلق %d · سقط %d' %
                  (len(cands), _urgent_cands, sent_now, _pending, _dropped_old), flush=True)
            print('AUDIT breaking=%d urgent=%d news=%d deferred=%d logged=%d missing=%d urgent_late=%d urgent_unlogged=%d' %
                  (len(cands), _urgent_sent, _normal_sent, _deferred, len(cands) - len(_miss), len(_miss),
                   _urgent_late, _unlogged))
            if _unlogged:
                print('GATE urgent_unlogged=%d — إصدار فيه بند عاجل من غير سطر' % _unlogged, flush=True)
                sys.exit(2)
            if _miss:
                try:
                    with open(os.path.join(HERE, '.findings.txt'), 'a', encoding='utf-8') as _f:
                        _f.write('[%s] AUDIT: %d بند breaking من غير سطر: %s\n' % (
                            datetime.datetime.now().astimezone().strftime('%Y-%m-%d %H:%M'), len(_miss),
                            ' | '.join((_i.get('title') or '')[:50] for _i in _miss[:5])))
                except Exception:
                    pass
        except Exception as _e:
            print('audit fail', str(_e)[:60])
        return
    print(__doc__)
    if args[0] == '--add-enc':
        import base64 as _b64
        from cryptography.hazmat.primitives import serialization, hashes
        from cryptography.hazmat.primitives.asymmetric import padding
        txt = open(args[1], encoding='utf-8').read().strip()
        if txt.startswith('NABD1:'):
            txt = txt[6:]
        key = serialization.load_pem_private_key(
            open(os.path.join(VAULT, 'enroll-private.pem'), 'rb').read(), password=None)
        def _rsa_decrypt(blob):
            return key.decrypt(blob, padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
        payload = _b64.b64decode(txt)
        try:
            env = json.loads(payload.decode('utf-8'))
            if isinstance(env, dict) and 'k' in env and 'd' in env:
                from cryptography.hazmat.primitives.ciphers.aead import AESGCM
                aes_raw = _rsa_decrypt(_b64.b64decode(env['k']))
                raw = AESGCM(aes_raw).decrypt(_b64.b64decode(env['iv']), _b64.b64decode(env['d']), None)
            else:
                raw = payload
        except (ValueError, UnicodeDecodeError):
            raw = _rsa_decrypt(payload)
        sub = json.loads(raw.decode('utf-8'))
        items = subs()
        if any(x.get('endpoint') == sub.get('endpoint') for x in items):
            print('already saved')
            return
        items.append(sub)
        save(SUBS, items)
        print('decrypted + saved, total', len(items))
        return
    if args[0] == '--add':
        sub = json.load(open(args[1], encoding='utf-8'))
        if 'endpoint' not in sub:
            print('bad subscription')
            return
        items = subs()
        if any(s.get('endpoint') == sub['endpoint'] for s in items):
            print('already saved')
            return
        items.append(sub)
        save(SUBS, items)
        print('saved, total', len(items))
        return
    if args[0] == '--list':
        print('subscriptions:', len(subs()))
        return
    if args[0] == '--test':
        n = int(args[1]) if len(args) > 1 and args[1].isdigit() else 1
        import time as _t
        for i in range(1, n + 1):
            t_title = 'نبض — إشعار تجريبي %d' % i
            t_body = 'لو وصلك ده، التنبيهات شغالة ✓ (%d)' % i
            if broadcast({'title': t_title, 'body': t_body,
                          'url': APP, 'tag': 'nabd-test-%d-%d' % (i, int(_t.time()))}):
                log_push(t_title, t_body, APP)
            if i < n:
                _t.sleep(3)
        return
    if args[0] == '--demo':
        import hashlib
        import urllib.parse
        import time as _t
        n = int(args[1]) if len(args) > 1 and args[1].isdigit() else 2
        d = load(os.path.join(HERE, 'news.json'), {})
        picks = [i for i in (d.get('items') or []) if i.get('url') and i.get('title')][:n]
        for it in picks:
            title, body = build_notice(it['title'], it, url=it.get('url') or '')
            tag = 'nabd-' + hashlib.sha1((it['url'] + '|' + str(_t.time())).encode('utf-8')).hexdigest()[:12]
            link = APP + '?a=' + urllib.parse.quote(it['url'], safe='')
            if broadcast({'title': title, 'body': body, 'url': link, 'tag': tag}):
                log_push(title, body, it['url'])
            _t.sleep(3)
        return
    if args[0] == '--breaking':
        import hashlib
        import urllib.parse
        import time as _t
        # المصدر الحقيقي: نفس الأخبار اللي التطبيق بيعرضها كعاجل (news.json)، مش قايمة يدوية
        news = load(os.path.join(HERE, 'news.json'), {})
        cands = [i for i in (news.get('items') or []) if i.get('breaking') and i.get('url')]
        manual = load(os.path.join(HERE, 'breaking.json'), {})
        pool = {}
        for name in ('news.json', 'archive.json'):
            d = load(os.path.join(HERE, name), {})
            for it in (d.get('items') or []):
                if it.get('url'):
                    pool.setdefault(it['url'].split('#')[0], it)
        for m in (manual.get('items') or []):
            u = (m.get('url') or '').strip()
            if u and u not in [c['url'] for c in cands]:
                it = pool.get(u.split('#')[0])
                if it:
                    cands.append(it)
        sent = load(SENT, [])
        JUNK = re.compile(r'جدول ترتيب|مواعيد مباريات|تحديث يومي|تحديث لحظي|نتائج الجولة|ترتيب الهدافين')
        sent_now, skipped = 0, 0
        for it in cands:
            url = it['url']
            head = (it.get('title') or '').strip()
            if url in sent:
                skipped += 1
                continue
            if JUNK.search(head):
                skipped += 1
                log_push('(متخطى) ' + head[:80], 'متخطى: صفحة جداول/مواعيد مش خبر عاجل', url, skipped_reason='صفحة جداول مش خبر')
                sent.append(url)
                continue
            if not head:
                skipped += 1
                continue
            if sent_now >= 6:
                break
            title, body = build_notice(head, it, url=url)
            tag = 'nabd-' + hashlib.sha1((url + '|' + str(_t.time())).encode('utf-8')).hexdigest()[:12]
            link = APP + '?a=' + urllib.parse.quote(url, safe='')
            if broadcast({'title': title, 'body': body, 'url': link, 'tag': tag}):
                log_push(title, body, url)
                sent_now += 1
            sent.append(url)
        save(SENT, sent[-800:])
        print('breaking sent', sent_now, '| skipped', skipped, '| candidates', len(cands))
        return
    print(__doc__)
    if args[0] == '--add-enc':
        import base64 as _b64
        from cryptography.hazmat.primitives import serialization, hashes
        from cryptography.hazmat.primitives.asymmetric import padding
        txt = open(args[1], encoding='utf-8').read().strip()
        if txt.startswith('NABD1:'):
            txt = txt[6:]
        key = serialization.load_pem_private_key(
            open(os.path.join(VAULT, 'enroll-private.pem'), 'rb').read(), password=None)
        def _rsa_decrypt(blob):
            return key.decrypt(blob, padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
        payload = _b64.b64decode(txt)
        try:
            env = json.loads(payload.decode('utf-8'))
            if isinstance(env, dict) and 'k' in env and 'd' in env:
                from cryptography.hazmat.primitives.ciphers.aead import AESGCM
                aes_raw = _rsa_decrypt(_b64.b64decode(env['k']))
                raw = AESGCM(aes_raw).decrypt(_b64.b64decode(env['iv']), _b64.b64decode(env['d']), None)
            else:
                raw = payload
        except (ValueError, UnicodeDecodeError):
            raw = _rsa_decrypt(payload)
        sub = json.loads(raw.decode('utf-8'))
        items = subs()
        if any(x.get('endpoint') == sub.get('endpoint') for x in items):
            print('already saved')
            return
        items.append(sub)
        save(SUBS, items)
        print('decrypted + saved, total', len(items))
        return
    if args[0] == '--add':
        sub = json.load(open(args[1], encoding='utf-8'))
        if 'endpoint' not in sub:
            print('bad subscription')
            return
        items = subs()
        if any(s.get('endpoint') == sub['endpoint'] for s in items):
            print('already saved')
            return
        items.append(sub)
        save(SUBS, items)
        print('saved, total', len(items))
        return
    if args[0] == '--list':
        print('subscriptions:', len(subs()))
        return
    if args[0] == '--test':
        n = int(args[1]) if len(args) > 1 and args[1].isdigit() else 1
        import time as _t
        for i in range(1, n + 1):
            t_title = 'نبض — إشعار تجريبي %d' % i
            t_body = 'لو وصلك ده، التنبيهات شغالة ✓ (%d)' % i
            if broadcast({'title': t_title, 'body': t_body,
                          'url': APP, 'tag': 'nabd-test-%d-%d' % (i, int(_t.time()))}):
                log_push(t_title, t_body, APP)
            if i < n:
                _t.sleep(3)
        return
    if args[0] == '--demo':
        import hashlib
        import urllib.parse
        import time as _t
        n = int(args[1]) if len(args) > 1 and args[1].isdigit() else 2
        d = load(os.path.join(HERE, 'news.json'), {})
        picks = [i for i in (d.get('items') or []) if i.get('url') and i.get('title')][:n]
        for it in picks:
            title, body = build_notice(it['title'], it, url=it.get('url') or '')
            tag = 'nabd-' + hashlib.sha1((it['url'] + '|' + str(_t.time())).encode('utf-8')).hexdigest()[:12]
            link = APP + '?a=' + urllib.parse.quote(it['url'], safe='')
            if broadcast({'title': title, 'body': body, 'url': link, 'tag': tag}):
                log_push(title, body, it['url'])
            _t.sleep(3)
        return
    if args[0] == '--breaking':
        import hashlib
        import urllib.parse
        import time as _t
        b = load(os.path.join(HERE, 'breaking.json'), {})
        items = b.get('items') or b.get('breaking') or []
        sent = load(SENT, [])
        fresh = [i for i in items if i.get('url') and i['url'] not in sent]
        if not fresh:
            print('no new breaking')
            return
        pool = {}
        for name in ('news.json', 'archive.json'):
            d = load(os.path.join(HERE, name), {})
            for it in (d.get('items') or []):
                if it.get('url'):
                    pool.setdefault(it['url'].split('#')[0], it)
        # (٣١/١٢ — قرار إيهاب) سياسة الإشعارات: استثناءات + تجميع + فاصل ٣٠ دقيقة + سقف ٦/يوم
        import notify_policy as NP
        cands, blocked = [], []
        for raw in fresh:
            url = raw['url']
            it = pool.get(url.split('#')[0]) or {}
            head = (it.get('title') or raw.get('title') or '').strip()
            if not head:
                continue
            why = NP.blocked_reason(head)
            lvl = NP.urgency(head, (it.get('summary') or it.get('details') or ''))
            if lvl is None:
                blocked.append((head, why or 'مش عاجل'))
                sent.append(url)          # يتعلم إنه اتشاف ومش هيتكرر
                continue
            cands.append((lvl, head, it, raw, url))
        for head, why in blocked:
            print('notify skip (%s): %s' % (why, head[:60]))
        urgent = [c for c in cands if c[0] == 'urgent']
        normal = [c for c in cands if c[0] == 'normal']
        normal.sort(key=lambda c: NP.priority_of(c[2]))
        if urgent:
            batch = urgent[:3]
            head = NP.batch_title([{'title': b[1]} for b in batch])
            first = batch[0]
            title, body = build_notice(first[1], first[2], first[3].get('source') or '', first[4])
            if len(batch) > 1:
                title = head[:120]
                body = ' · '.join(b[1][:60] for b in batch)[:200]
            tag = 'nabd-' + hashlib.sha1(('|'.join(b[4] for b in batch) + str(_t.time())).encode('utf-8')).hexdigest()[:12]
            link = APP + '?a=' + urllib.parse.quote(first[4], safe='')
            if broadcast({'title': title, 'body': body, 'url': link, 'tag': tag}):
                for b in batch:
                    log_push(b[1], body, b[4])
                    sent.append(b[4])
                print('breaking sent (urgent, %d مجمّع)' % len(batch))
            else:
                print('breaking urgent broadcast failed')
        elif normal:
            ok, why = NP.normal_send_allowed()
            if not ok:
                print('notify hold (%s): %s' % (why, normal[0][1][:60]))
            else:
                lvl, head, it, raw, url = normal[0]
                title, body = build_notice(head, it, raw.get('source') or '', url)
                tag = 'nabd-' + hashlib.sha1((url + '|' + str(_t.time())).encode('utf-8')).hexdigest()[:12]
                link = APP + '?a=' + urllib.parse.quote(url, safe='')
                if broadcast({'title': title, 'body': body, 'url': link, 'tag': tag}):
                    log_push(title, body, url)
                    sent.append(url)
                    print('breaking sent (normal 1)')
        save(SENT, sent[-500:])
        return
    print(__doc__)


if __name__ == '__main__':
    main()
