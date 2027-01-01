# -*- coding: utf-8 -*-
"""سياسة الإشعارات (قرار إيهاب ٣١/١٢ ١١:٢٦ص):
- «عاجل» = واقعة صلبة، وممنوع: ملخصات الأسعار اليومية · المقالات التلخيصية · إعلانات السياسات
  من غير قرار محدد · «عام سعيد/توقعات».
- حد أقصى: إشعار عادي واحد كل ٣٠ دقيقة، و٦ في اليوم. أكتر من حدث = إشعار واحد مجمّع.
- الأولوية عند التزاحم: مصر > عالم > أسواق.
- العاجل الحقيقي مستثنى من الحد الأقصى، وممنوع يتكرر.
"""
import json, os, re, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, '.notify_log.jsonl')
NORMAL_GAP_MIN = 30
NORMAL_DAILY_CAP = 6

HARD = ('انفجار', 'حريق', 'وفاة', 'توفي', 'مصرع', 'حادث', 'القبض', 'ضبط', 'حكم', 'حبس',
        'قرار جمهوري', 'قرار وزاري', 'تعويم', 'إيقاف', 'انقطاع', 'إخلاء', 'قتلى', 'مقتل',
        'استقالة', 'إقالة', 'سيول', 'زلزال', 'غرق', 'اشتعال', 'تصادم', 'انهيار', 'إصابة',
        'مصابين', 'غلق', 'توقف')

PRICE_DAILY = re.compile(r'(سعر|أسعار)\s+(الدولار|الذهب|اليورو|الفضة|السلع|العملات|الجرام|عيار)'
                         r'|(الدولار|الذهب|الفضة|السلع)\s+(اليوم|الآن|الخميس|الجمعة|السبت|الأحد|الإثنين|الثلاثاء|الأربعاء)')
ROUNDUP = re.compile(r'مفاجآت|أبرز أحداث|حصاد|تعرف على|أهم أحداث|أبرز ما حدث|ملخص|في سطور|بالأرقام|أقوى لحظات|أفضل لاعب')
POLICY = re.compile(r'خطة حكومية|توجه حكومي|دراسة|استعدادات|تعكف|تدرس|تعتزم|مقترح|مشروع قانون')
DECISION = re.compile(r'قرار|موافقة|إقرار|تعويم|إحالة|تصديق|توقيع|إطلاق|افتتاح')
HOLIDAY = re.compile(r'عام سعيد|توقعات|استعدادات العام|العام الجديد|حصاد العام')


def _t(x):
    return re.sub(r'\s+', ' ', (x or '')).strip()


# (٣١/١٢ — طلب الأب) «عاجل» بقى حدث كبير فعلاً، مش أي خبر فيه كلمة قوية:
# انفجار/كارثة · وفيات أو إصابات بأعداد · قرار جمهوري/حكومي مؤثر · حكم قضائي كبير ·
# تعويم أو قرار مركزي · تصعيد عسكري. التصريحات («قال/يدعو/أكد») والملخصات عمرها ما تبقى عاجل.
BIG = (
    r'(انفجار|حريق هائل|حريق كبير|فيضان|سيول|انهيار عقار|انهيار مبنى|كارثة)',
    r'غرق\s*(عبارة|مركب|قارب|لنش|أشخاص|عشرات)',
    r'قرار\s*(جمهوري|رئيس الوزراء|حكومي|وزاري)',
    r'(تعويم الجنيه|تعويم العملة|قرار المركزي|البنك المركزي.*(رفع|خفض) الفائدة|الفيدرالي.*(رفع|خفض) الفائدة)',
    r'(حكم|قضت المحكمة|حكمت المحكمة).*(حبس|سجن|إعدام|براءة|مؤبد)',
    r'(إعدام|مؤبد)\s*(ل|\d|على)',
    r'(غارة|ضربة|قصف|هجوم|اجتياح|تصعيد)\s*(إسرائيلي|جوي|عسكري|إيراني|أمريكي|تركي|روسي)?.*'
    r'(قتل|قتلى|شهداء|مصاب|دمار|اجتياح)',
    r'(تصعيد عسكري|اجتياح بري|حرب شاملة|ضربة عسكرية|عملية عسكرية واسعة)',
)
NOT_URGENT = (
    r'^(قال|أكد|أعلن|يدعو|دعا|بحث|ناقش|توقع|توقعات|كشف|نفى|أشار|أوضح)',
    r'(مفاجآت|حصاد|أبرز|ملخص|تعرف على|بالأرقام|أفضل لاعب|أقوى لحظات|في سطور|تقرير:)',
    r'(أسعار|سعر)\s+(الذهب|الدولار|النحاس|الفضة|اليورو|العملات)',
    r'(الذهب|الدولار|النحاس|الفضة|اليورو|المعادن).*(يسجل|يقفز|يرتفع|ينخفض|انخفاض|ارتفاع|قفزة)',
    r'(الدوري|المونديال|مباراة|لاعب|فريق|هدف|كاس)',
    # (٣١/١٢ — طلب الأب) تشكيلات الفرق ومتابعاتها مش عاجل
    r'(تشكيل|استبعاد|قائمة الفريق|غيابات|خط الوسط|خط الدفاع|يقود هجوم|ثنائي|ثلاثي)',
    # تعليقات وتصريحات الخبراء مش حدث
    r'^(خبير|محلل|مراقب|خبراء|مصدر|تقرير|دراسة|رأي)',
    r'(خبير استراتيجي|خبير اقتصادي|محلل سياسي|في تصريحات|صرح|أشار إلى أن)',
    # نشاط رسمي روتيني (جولات تفقد ولجان امتحانات) مش حدث كبير
    r'(يتفقد|تفقد|جولة تفقدية|لجان الامتحانات|افتتاح معرض|رئيس جامعة|وكيل الوزارة|مدير المديرية)',
)


# ===== (١/١ — طلب الأب) قاعدة «حدث كبير» بالمعنى مش بالكلمات =====
# الفلتر مبقاش يعتمد على كلمة «عاجل» في العنوان، ولا على أي كلمة واحدة.
# لو البند واقع في أي بند من دول → عاجل، بغض النظر عن أي فلتر تاني
# (سقف الساعة/اليوم وساعات الهدوء بس هما اللي يوقفوه).

TARGET = (r'(ناقلة|ناقلات|ناقلتي|ناقلتين|منشأة\s*نفط|منشآت\s*نفط|مصفاة|مصافي|حقل\s*نفط|حقل\s*غاز|أنابيب|خط\s*أنابيب|'
          r'ميناء|مواني|مطار|مطارات|سفارة|قنصلية|مصنع|مصانع|محطة\s*كهرباء|محطة\s*غاز|محطة\s*طاقة|'
          r'مضيق|هرمز|باب\s*المندب|قناة\s*السويس|منصة\s*نفط|خزان\s*وقود|مستودع\s*وقود)')
ATTACK = (r'(انفجار|انفجارات|تفجير|تفجيرات|حريق|حريق\s*هائل|اندلاع\s*(النيران|الحريق)|اشتغال|اشتعال|'
          r'هجوم|هجمات|تخريب|استهداف|قصف|غارة|غارات|ضربة|ضربات|سطو\s*مسلح|اعتداء|اصطدام|ألغام|الغام)')

MILITARY_STRONG = r'(ضربة|ضربات|غارة|غارات|قصف|اجتياح|توغل\s*بري|عملية\s*عسكرية|هجوم\s*عسكري|هجمات|اشتباكات|معارك)'
MILITARY_SOFT = r'(تصعيد\s*عسكري|تهديد\s*ب(?:شن\s*)?ضربة|حشود\s*عسكرية|استعدادات\s*عسكرية|فتح\s*الملاجئ|الملاجئ)'
GEO = (r'(مصر|غزة|رفح|إسرائيل|القدس|الضفة|إيران|العراق|سوريا|لبنان|اليمن|السعودية|تركيا|روسيا|أوكرانيا|'
       r'أمريكا|واشنطن|الصين|تايوان|كوريا|باكستان|الهند|ليبيا|السودان|الأردن|البحرين|قطر|الكويت|الإمارات|'
       r'هرمز|البحر\s*الأحمر|الشرق\s*الأوسط|المنطقة|الناتو|حلف\s*الأطلسي)')

DISASTER = (r'(تسونامي|إعصار|اعصار|فيضان\s*(مدمّر|مدمر|كبير|هائل)|سيول\s*(جارفة|مدمرة)|'
            r'زلزال\s*(مدمر|مدمّر))')
CASUALTY_W = r'(مقتل|قتيل|قتلى|شهيد|شهداء|مصاب|مصابين|جرحى|جريح|وفيات|قتل|مصرع|إصابة|اصابة)'
BIG_WORDS = (r'(اغتيال|إعلان\s*الحرب|حالة\s*طوارئ|تعليق\s*الدستور|حالة\s*حرب|وقف\s*إطلاق\s*النار|وقف\s*النار|إيقاف\s*التداول|تعليق\s*التداول|'
             r'تعويم\s*(الجنيه|العملة)|قرار\s*البنك\s*المركزي|عقوبات\s*(على|اقتصادية)|رسوم\s*(جمركية|على))')
OIL_PCT = re.compile(r'(نفط|النفط|برنت|خام|بترول|غاز)[^.]{0,60}?(\d+(?:[.,]\d+)?)\s*(%|٪|بالمئة)')
MAG = re.compile(r'زلزال[^.]{0,40}?(\d+(?:[.,]\d+)?)')

AR_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')


def _n(s):
    return (s or '').translate(AR_DIGITS)


def _near(t, a, b, win=45):
    """هل فيه كلمة من a وكلمة من b قريبين من بعض (جوّه win حرف)؟"""
    for ma in re.finditer(a, t):
        seg = t[max(0, ma.start() - win):ma.end() + win]
        if re.search(b, seg):
            return True
    return False


def _casualty_count(t):
    """عدد القتلى/المصابين في حادث واحد (١٠+ = حدث كبير).
    بيقبل الرقم الملاصق للكلمة بس، ومش بيعدّ «٣٥٠ ألف مصاب بأمراض مزمنة» كحادث."""
    best = 0
    for m in re.finditer(CASUALTY_W, t):
        lo, hi = max(0, m.start() - 12), min(len(t), m.end() + 18)
        seg = _n(t[lo:hi])
        if re.search(r'(ألف|آلاف|مليون|ملايين)', seg):
            continue
        if re.search(r'(بأمراض|بالمرض|للعلاج|من المرضى|مرضى)', seg):
            continue
        nums = [int(x) for x in re.findall(r'\d+', seg) if int(x) < 1000]
        if nums:
            best = max(best, max(nums))
        if re.search(r'(عشرات|مئات)', seg):
            best = max(best, 10)
    return best


def is_big_event(t):
    """حدث كبير بالمعنى: انفجار/هجوم على هدف حيوي · عمل عسكري · كارثة · وفيات ١٠+ ·
    اغتيال · اقتصاد كبير · قرار سيادي."""
    t = _n(_t(t))
    if not t:
        return False
    # سؤال أو تحليل أو فيديو محاكاة = مش واقعة
    if t.rstrip().endswith('؟') or re.match(r'^[\s«"]*(هل|كيف|ماذا|لماذا|متى|أين)\b', t):
        return False
    if re.search(r'[؟?]', t[:70]) and re.search(r'(شاهد|رد\b|يكشف|موقفه|حوار|حقيقة|لماذا|هل)', t):
        return False
    if re.search(r'(وقف\s*الاغتيالات|منع\s*الاغتيال|نزع\s*سلاح)', t):
        return False
    if re.search(r'(يحاكي|محاكاة|فيديو\s*(إيراني|يرصد|يحاكي))', t):
        return False
    # ١) انفجار/حريق/هجوم/تخريب على هدف حيوي
    if _near(t, ATTACK, TARGET) or _near(t, TARGET, ATTACK):
        return True
    # ٢) عمل عسكري — مع استثناء النفي («لا توجد ضربات وشيكة» مش حدث)
    for _m in re.finditer(MILITARY_STRONG, t):
        _back = t[max(0, _m.start() - 40):_m.start()]
        if re.search(r'\b(لا|لم|لن|دون|نفي|نفى|ينفي|مفيش|ليس)\b', _back):
            continue
        return True
    if re.search(MILITARY_SOFT, t) and re.search(GEO, t):
        return True
    # ٣) كوارث
    if re.search(DISASTER, t):
        return True
    m = MAG.search(t)
    if m:
        try:
            if float(m.group(1).replace(',', '.')) >= 6:
                return True
        except Exception:
            pass
    # ٤) وفيات/إصابات بأعداد (١٠+) واغتيال
    if _casualty_count(t) >= 10:
        return True
    if re.search(r'اغتيال', t):
        return True
    # ٥) اقتصاد كبير
    if re.search(BIG_WORDS, t):
        return True
    mo = OIL_PCT.search(t)
    if mo:
        _seg = t[max(0, mo.start() - 40):mo.end() + 40]
        _annual = re.search(r'(سنو|للعام|منذ|خلال|بمكاسب|تصل\s*إلى)', _seg)
        try:
            if float(mo.group(2).replace(',', '.')) >= 5 and not _annual:
                return True
        except Exception:
            pass
    # ٦) قرار سيادي
    if re.search(r'(حرب|سلام)\s*(شامل|أو|أو\s*سلام)|إعلان\s*سلام|اتفاق\s*سلام|معاهدة\s*سلام', t):
        return True
    return False


# (١/١ — طلب الأب) ترتيب الخطورة: مين يتقدّم في الطابور لما السقف يفتح
SEV_INFRA = (r'(ناقلة|ناقلات|مصفاة|مصافي|منشأة\s*نفط|منشآت\s*نفط|حقل\s*نفط|حقل\s*غاز|أنابيب|خط\s*أنابيب|'
             r'ميناء|مواني|مضيق|هرمز|باب\s*المندب|قناة\s*السويس|منصة\s*نفط|خزان\s*وقود|محطة\s*كهرباء|مطار)')
SEV_STRIKE = r'(ضربة|ضربات|غارة|غارات|قصف|اجتياح|هجمات|اشتباكات|معارك)'
SEV_DEAD = r'(شهيد|شهداء|قتيل|قتلى|مقتل|مصاب|مصابين|جرحى|استشهاد)'
SEV_QUAKE = r'زلزال'
SEV_CENTRAL = (r'(البنك\s*المركزي|تعويم|إيقاف\s*التداول|تعليق\s*التداول|قرار\s*جمهوري|'
               r'وقف\s*إطلاق\s*النار|حالة\s*طوارئ)')


def severity(title):
    """٠ أعلى خطورة: منشآت نفطية/ملاحية · ١ ضربات بسقوط ضحايا · ٢ زلزال · ٣ قرار مركزي · ٤ الباقي."""
    t = _n(_t(title))
    if re.search(SEV_INFRA, t):
        return 0
    if re.search(SEV_STRIKE, t) and re.search(SEV_DEAD, t):
        return 1
    if re.search(SEV_QUAKE, t):
        return 2
    if re.search(SEV_CENTRAL, t):
        return 3
    return 4


def is_big(t):
    return any(re.search(p, t) for p in BIG)


def urgency(title, body=''):
    """'urgent' لو حدث كبير فعلاً، 'normal' لو خبر عادي، None لو مينفعش يتبعت كإشعار.
    (١/١ — طلب الأب) الحدث الكبير بيغلب أي فلتر تاني."""
    t = _t(title)
    if is_big_event(t):
        return 'urgent'
    if HOLIDAY.search(t):
        return None
    if POLICY.search(t) and not DECISION.search(t):
        return None
    if PRICE_DAILY.search(t):
        return None
    if ROUNDUP.search(t) and not any(k in t for k in HARD):
        return None
    # تصريح أو ملخص أو سعر أو رياضة = عادي، مهما كانت الكلمات
    if any(re.search(p, t) for p in NOT_URGENT):
        return 'normal'
    if is_big(t):
        return 'urgent'
    return 'normal'


def blocked_reason(title):
    t = _t(title)
    if is_price_item(t):
        return 'سعر/تداول — بيتجمع في موجز ٨ص و٩م'
    if quiet_hours():
        return 'ساعات هدوء (٢٣:٠٠–٠٧:٠٠) — هيتجمع لأول موعد بعد ٧ص'
    if HOLIDAY.search(t):
        return 'عام سعيد/توقعات'
    if POLICY.search(t) and not DECISION.search(t):
        return 'إعلان سياسة بدون قرار'
    if PRICE_DAILY.search(t):
        return 'ملخص أسعار يومي'
    if ROUNDUP.search(t) and not any(k in t for k in HARD):
        return 'مقال تلخيصي'
    if POLICY.search(t) and not DECISION.search(t):
        return 'إعلان سياسة بدون قرار'
    return ''


def _log_rows():
    rows = []
    try:
        for line in open(LOG, encoding='utf-8'):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    except Exception:
        pass
    return rows


def normal_send_allowed(now=None):
    """هل مسموح بإشعار عادي دلوقتي؟ (فاصل ٣٠ دقيقة + ٦ في اليوم)"""
    now = now or datetime.datetime.now().astimezone()
    rows = [r for r in _log_rows() if r.get('result') == 'sent']
    today = now.date()
    n_today = 0
    last = None
    for r in rows:
        try:
            ts = datetime.datetime.fromisoformat(r['ts'])
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=now.tzinfo)
        except Exception:
            continue
        if ts.date() == today:
            n_today += 1
        if last is None or ts > last:
            last = ts
    if n_today >= NORMAL_DAILY_CAP:
        return False, 'السقف اليومي %d' % NORMAL_DAILY_CAP
    if last and (now - last).total_seconds() < NORMAL_GAP_MIN * 60:
        mins = int((now - last).total_seconds() / 60)
        return False, 'آخر إشعار قبل %d دقيقة (الفاصل %d)' % (mins, NORMAL_GAP_MIN)
    return True, ''


PRIORITY = {'egypt': 0, 'world': 1, 'markets': 2, 'stocks': 3, 'sport': 4, 'global': 5, 'weather': 6}


def priority_of(it):
    return PRIORITY.get((it or {}).get('tab') or '', 9)


def batch_title(items, limit=3):
    """عنوان مجمّع: «٣ أخبار عاجلة: …»."""
    heads = [_t((i.get('title') or ''))[:70] for i in items[:limit]]
    if len(heads) == 1:
        return heads[0]
    n = len(items[:limit])
    words = ['خبرين', '٣ أخبار', '٤ أخبار', '٥ أخبار']
    label = words[min(n, 5) - 2] if n >= 2 else 'خبر'
    return '%s عاجلة: %s' % (label, ' · '.join(heads))

# (٣١/١٢ — طلب الأب) ساعات هدوء: ممنوع أي push من ٢٣:٠٠ لـ٠٧:٠٠ (القاهرة).
QUIET_START, QUIET_END = 23, 7


def quiet_hours(now=None):
    now = now or datetime.datetime.now().astimezone()
    return now.hour >= QUIET_START or now.hour < QUIET_END


PRICE_ANY = re.compile(r'(الذهب|الدولار|الفضة|اليورو|النحاس|الجنيه|العملات|البورصة|الأسهم|المؤشر)'
                       r'.*(اليوم|الآن|الخميس|الجمعة|السبت|الأحد|الإثنين|الثلاثاء|الأربعاء|سعر|أسعار|يرتفع|ينخفض|يقفز|انخفاض|ارتفاع|مستهل|تعاملات)'
                       r'|(سعر|أسعار)\s*ل{0,2}\s*[^\s]{0,2}(ذهب|دولار|فضة|يورو|نحاس|جنيه|عملات|لحوم|خضار|فاكهة|سلع|دقيق|سكر|زيت|أرز)')


def is_price_item(title):
    """خبر سعر/تداول يومي — بيتجمع في موجز ٨ص و٩م، مش push منفصل."""
    return bool(PRICE_ANY.search(_t(title)))

