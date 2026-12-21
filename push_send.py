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
    return ''


def _one_sentence(it):
    for key in ('khulasa', 'summary'):
        t = re.sub(r'\s+', ' ', (it.get(key) or '')).strip()
        if len(t) >= 25:
            cut = re.split(r'(?<=[.!؟])\s', t)[0]
            if len(cut) > 140:
                cut = cut[:140].rsplit(' ', 1)[0] + '…'
            return cut
    return ''


def build_notice(head, it, extra_src='', url=''):
    """نص الإشعار: عنوان واضح + جملة واحدة مفهومة (ولو مفيش جملة، العنوان نفسه)."""
    head = re.sub(r'\s+', ' ', (head or '')).strip()
    # المصادر بتحط «عاجل |» أو «عاجل:» في العنوان، فبنتشالها عشان ميبقاش «عاجل: عاجل»
    head = re.sub(r'^(?:عاجل|عااااجل|breaking)\s*[:|\-\u2013\u2014]+\s*', '', head, flags=re.I).strip()
    head = re.sub(r'^\W+', '', head).strip()
    src = _arabic_source(it.get('source') or extra_src, url or it.get('url') or '')
    tabs = it.get('tabs') or ([it.get('tab')] if it.get('tab') else [])
    tnames = [TAB_AR[t] for t in tabs if t in TAB_AR]
    tail = (' · تاب ' + ' و'.join(tnames)) if tnames else ''
    sentence = _one_sentence(it)
    if sentence:
        body = sentence + (' — ' + src if src else '') + tail
    else:
        body = head[:140] + ('…' if len(head) > 140 else '') + (' — ' + src if src else '') + tail
    return 'عاجل: ' + head, body


def log_push(title, body, url='', skipped_reason='', deduped=''):
    items = load(PUSHLOG, [])
    rec = {'ts': datetime.datetime.now().astimezone().replace(microsecond=0).isoformat(),
           'title': title, 'body': body, 'url': url}
    if skipped_reason:
        rec['skipped'] = skipped_reason
    if deduped:
        rec['deduped'] = deduped
    items.append(rec)
    items = items[-20:]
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


def _same_story(a, b):
    """نفس الواقعة من تابين مختلفين؟ (نفس منطق فلتر التكرار)"""
    if not a or not b:
        return False
    if _similar(a, b) >= 0.6:
        return True
    return bool(_shared_names(a, b))


def _event_cmp(a, b):
    """(نفس الحدث؟, رقم الحدث في أ, رقم الحدث في ب)"""
    pa, ta, na = _event_sig(a)
    pb, tb, nb = _event_sig(b)
    same = bool(pa and pb and ta and tb and pa == pb and ta == tb)
    return same, na, nb


def _is_dup(title, body, refs):
    """يرجّع (action, reason) — action: '' يعدّي · 'dup' يتلغي · 'update' يعدّي كتحديث.

    refs: [(عنوان مرجعي, نص مرجعي, وقت الإرسال أو None)]
    التشابه بيتقاس على العنوانين بس، وبصمة الحدث على العنوان + النص.
    نفس الحدث ونفس الرقم = تكرار · الرقم زاد = تحديث (بس إشعار واحد كل 30 دقيقة) ·
    الرقم قل أو فضل زي ما هو = تكرار · حدث مختلف = يعدّي.
    أي مرجع بيقول «تكرار» بيغلب أي مرجع بيقول «تحديث».
    """
    tfull = title + ' ' + (body or '')
    acts = {}
    for rt, rb, ts in refs:
        rfull = (rt or '') + ' ' + (rb or '')
        same, ma, mb = _event_cmp(tfull, rfull)
        sim = _similar(title, rt or '')
        if same and sim < 0.45:
            same = False
        if not same and sim < 0.6 and _shared_names(tfull, rfull):
            # نفس الواقعة بصياغتين مختلفتين (مصدرين مختلفين): أسماء/كلمات مميزة مشتركة
            same = True
        if same:
            if ma is not None and (mb is None or ma > mb):
                if ts is None:
                    acts.setdefault('update', 'نفس الحدث بعدد أكبر داخل نفس الدفعة')
                    continue
                try:
                    gap = (datetime.datetime.now().astimezone() - ts).total_seconds() / 60.0
                except Exception:
                    gap = 999
                if gap < 30:
                    acts.setdefault('dup', 'نفس الحدث — اتكلمنا عنه قبل %d دقيقة' % int(gap))
                else:
                    acts.setdefault('update', ('تحديث بعدد أكبر (كان %d وبقى %d)' % (mb, ma))
                                    if mb is not None else ('تحديث بعدد جديد (%d)' % ma))
            else:
                acts.setdefault('dup', 'نفس الحدث بنفس الرقم')
            continue
        if sim >= 0.6:
            acts.setdefault('dup', 'تشابه %d%%' % int(sim * 100))
    if 'dup' in acts:
        return 'dup', acts['dup']
    if 'update' in acts:
        return 'update', acts['update']
    return '', ''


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


def soft_reason(head, body=''):
    """سبب تخطي الإشعار لو خبر لين، أو '' لو يستاهل يتبعت."""
    h = _nz(head)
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

        # بند واحد لكل واقعة عبر التابات: نفس الخبر في تابين يتبعت مرة واحدة ويذكر التابين
        _merged = []
        for _it in cands:
            _hit = None
            for _m in _merged:
                if _same_story(_m.get('title') or '', _it.get('title') or ''):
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
        cands = _merged
        JUNK = re.compile(r'جدول ترتيب|مواعيد مباريات|تحديث يومي|تحديث لحظي|نتائج الجولة|ترتيب الهدافين')
        recent = _recent_notices(6)
        DRY = '--dry' in args
        sent_now, skipped, deduped = 0, 0, 0
        chosen = []          # (rank, title, body, url, item) — واحد لكل واقعة في الدورة دي
        for it in cands:
            url = it['url']
            head = (it.get('title') or '').strip()
            if not head:
                skipped += 1
                continue
            if url in sent:
                skipped += 1
                continue
            if JUNK.search(head):
                skipped += 1
                if not DRY:
                    log_push('(متخطى) ' + head[:80], 'متخطى: صفحة جداول/مواعيد مش خبر عاجل', url,
                             skipped_reason='صفحة جداول مش خبر')
                sent.append(url)
                continue
            sreason = soft_reason(head, it.get('summary') or it.get('khulasa') or '')
            if sreason:
                skipped += 1
                if DRY:
                    print('  SKIP |', it.get('source'), '|', head[:60], '|', sreason)
                else:
                    log_push('(متخطى) ' + head[:80], 'متخطى: ' + sreason, url, skipped_reason=sreason)
                sent.append(url)
                continue
            title, body = build_notice(head, it, url=url)
            text = title + ' ' + body
            # 1) نفس الواقعة اتبعتت في آخر 6 ساعات؟ (تشابه 60% أو نفس بصمة الحدث)
            _refs = []
            for rec in recent:
                try:
                    _ts = datetime.datetime.fromisoformat(rec.get('ts', ''))
                except Exception:
                    _ts = None
                _refs.append((rec.get('title', ''), rec.get('body', ''), _ts))
            action, why = _is_dup(title, body, _refs)
            if action == 'dup':
                deduped += 1
                if not DRY:
                    log_push('(مكرر) ' + head[:80], 'اتمنع: ' + why, url, deduped='نفس الواقعة — ' + why)
                if DRY:
                    print('  DEDUP |', it.get('source'), '|', head[:60], '|', why)
                sent.append(url)
                continue
            if action == 'update':
                _w = why[8:] if why.startswith('تحديث ') else why
                body = 'تحديث — ' + _w + '\n' + body
                text = title + ' ' + body
            # 2) نفس الواقعة من أكتر من مصدر في نفس الدورة: واحد بس، الأعلى ترتيب
            twin = None
            _tact = ''
            for c in chosen:
                _tact, _tw = _is_dup(title, body, [(c[1], c[2], None)])
                if _tact:
                    twin = c
                    break
            rank = _src_rank(it.get('source'))
            if twin and _tact == 'update':
                # نفس الحدث بعدد أكبر داخل نفس الدفعة: التحديث الجديد بياخد مكان القديم
                chosen.remove(twin)
                if DRY: print('  UPDATE |', it.get('source'), '|', head[:60], '| استبدل رقم أقدم')
                twin = None
            if twin:
                deduped += 1
                if rank < twin[0]:
                    chosen.remove(twin)
                    if DRY: print('  DEDUP |', twin[4].get('source'), '|', twin[1][:60], '| مصدر أقل ترتيب')
                    else: log_push('(مكرر) ' + twin[1][:80], 'اتمنع: نفس الواقعة من مصدر أقل ترتيب', twin[3],
                                   deduped='نفس الواقعة — اتختار مصدر أعلى')
                else:
                    if DRY: print('  DEDUP |', it.get('source'), '|', head[:60], '| المصدر الأعلى اتبعت')
                    else: log_push('(مكرر) ' + head[:80], 'اتمنع: نفس الواقعة اتبعتت من مصدر أعلى ترتيب (%s)' % twin[4].get('source', ''),
                                   url, deduped='نفس الواقعة — المصدر الأعلى اتبعت')
                    sent.append(url)
                    continue
            chosen.append((rank, title, body, url, it))

        chosen.sort(key=lambda x: x[0])
        if DRY:
            print('DRY RUN — هيتبعت %d من %d مرشح (اتمنع %d)' % (len(chosen[:6]), len(cands), deduped))
            for rank, title, body, url, it in chosen[:6]:
                print('  SEND |', it.get('source'), '|', title[:70])
                print('       |', body[:110])
            return
        for rank, title, body, url, it in chosen[:6]:
            tag = 'nabd-' + hashlib.sha1((url + '|' + str(_t.time())).encode('utf-8')).hexdigest()[:12]
            link = APP + '?a=' + urllib.parse.quote(url, safe='')
            if broadcast({'title': title, 'body': body, 'url': link, 'tag': tag}):
                log_push(title, body, url)
                sent_now += 1
            sent.append(url)
        save(SENT, sent[-800:])
        print('breaking sent %d | deduped %d | skipped %d | candidates %d' % (sent_now, deduped, skipped, len(cands)))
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
        for raw in fresh[:3]:
            url = raw['url']
            it = pool.get(url.split('#')[0]) or {}
            head = (it.get('title') or raw.get('title') or '').strip()
            if not head:
                print('skip (no headline):', url[:60])
                continue
            title, body = build_notice(head, it, raw.get('source') or '', url)
            tag = 'nabd-' + hashlib.sha1((url + '|' + str(_t.time())).encode('utf-8')).hexdigest()[:12]
            link = APP + '?a=' + urllib.parse.quote(url, safe='')
            if broadcast({'title': title, 'body': body, 'url': link, 'tag': tag}):
                log_push(title, body, url)
            sent.append(url)
        save(SENT, sent[-500:])
        print('breaking sent', len(fresh[:3]))
        return
    print(__doc__)


if __name__ == '__main__':
    main()
