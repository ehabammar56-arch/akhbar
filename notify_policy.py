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
    r'زلزال\s*(بقوة|بدرجة|درجات|ريختر|يضرب)',
    r'غرق\s*(عبارة|مركب|قارب|لنش|أشخاص|عشرات)',
    r'(\d+|عشرات|مئات|آلاف)\s*(قتيل|قتلى|شهيد|شهداء|مصاب|مصابين|جرحى|وفيات)',
    r'(مقتل|مصرع|وفاة|استشهاد)\s*(\d+|عشرات|مئات|طفل|أطفال|مدنيين|سيدة|نساء)',
    r'قرار\s*(جمهوري|رئيس الوزراء|حكومي|وزاري)',
    r'(تعويم الجنيه|تعويم العملة|قرار المركزي|البنك المركزي.*(رفع|خفض) الفائدة|الفيدرالي.*(رفع|خفض) الفائدة)',
    r'(حكم|قضت المحكمة|حكمت المحكمة).*(حبس|إعدام|براءة|مؤبد)',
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


def is_big(t):
    return any(re.search(p, t) for p in BIG)


def urgency(title, body=''):
    """'urgent' لو حدث كبير فعلاً، 'normal' لو خبر عادي، None لو مينفعش يتبعت كإشعار."""
    t = _t(title)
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

