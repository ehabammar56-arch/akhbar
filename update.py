#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يبني news.json من مصادر عربية مباشرة + جوجل نيوز. Stdlib فقط — يشتغل على GitHub Actions."""
import json, urllib.request, urllib.parse, re, html, email.utils, datetime, os, sys, time
import clean_data
import socket as _sock
_sock.setdefaulttimeout(12)  # مفيش طلب يعلّق الدورة

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"}
CAIRO = datetime.timezone(datetime.timedelta(hours=2))
NOW = datetime.datetime.now(CAIRO)
MAX_AGE_HOURS = 168   # سقف عمر الخبر في الفيد: أسبوع — أي حاجة أقدم من كده متعرضش
HERE = os.path.dirname(os.path.abspath(__file__))

QUERIES = [
    ("مصر", "egypt"), ("أخبار مصر اليوم", "egypt"), ("الحكومة المصرية", "egypt"),
    ("وزارة الداخلية المصرية", "egypt"), ("محافظات مصر", "egypt"), ("السيسي", "egypt"),
    ("مجلس النواب المصري", "egypt"), ("وزارة الصحة المصرية", "egypt"), ("التعليم في مصر", "egypt"),
    ("القاهرة اليوم", "egypt"), ("الإسكندرية اليوم", "egypt"), ("أسعار السلع في مصر", "egypt"),
    ("اقتصاد مصر", "markets"), ("الذهب", "markets"), ("سعر الدولار", "markets"),
    ("البورصة المصرية", "stocks"), ("EGX30", "stocks"), ("نتائج أعمال الشركات المقيدة", "stocks"),
    ("توزيعات الأرباح الشركات المصرية", "stocks"), ("البورصة المصرية اليوم", "stocks"),
    ("النفط", "markets"), ("الشرق الأوسط", "world"), ("عالم", "world"),
    ("غزة", "world"), ("أوكرانيا", "world"),
    ("طقس مصر", "weather"), ("الأحوال الجوية في مصر", "weather"), ("موجة حارة", "weather"),
    ("البورصة العالمية", "global"), ("وول ستريت", "global"), ("الأسواق العالمية", "global"),
    ("الفيدرالي الأمريكي", "global"), ("وول ستريت اليوم", "global"),
    ("الأسهم الأمريكية اليوم", "global"), ("البورصات الأوروبية اليوم", "global"),
    ("الدوري المصري", "sport"), ("الأهلي والزمالك", "sport"), ("منتخب مصر كرة القدم", "sport"),
    ("الدوري الإنجليزي", "sport"), ("دوري أبطال أوروبا", "sport"),
    # (١/١ — طلب الأب) توسيع استعلامات الرياضة ومصر: بنود أكتر بتعدّي نفس بوابة الجودة
    ("نتائج مباريات اليوم", "sport"), ("الدوري السعودي", "sport"),
    ("منتخب مصر", "sport"), ("بطولة أفريقيا", "sport"), ("الدوري الإسباني", "sport"),
    ("انتقالات اللاعبين", "sport"), ("كأس مصر", "sport"),
    ("أخبار المحافظات", "egypt"), ("النيابة العامة المصرية", "egypt"),
    ("هيئة الرقابة الإدارية", "egypt"), ("البنك المركزي المصري", "egypt"),
    ("أسعار الذهب في مصر", "egypt"), ("التأمين الصحي المصري", "egypt"),
    ("مشروعات مصر القومية", "egypt"), ("الأزهر الشريف", "egypt"),
]
# (٣١/١٢ — طلب الأب) الاستعلامات بتتوزّع على ٤ دورات: كل run بيسأل ربع الاستعلامات بس،
# بدل ٤١ استعلام كل ١٠ دقايق — ده اللي كان بيجيب ٥٠٣ من جوجل نيوز.
QUERY_ROTATION = 4
_ALL_QUERIES = list(QUERIES)

DIRECT = [
    ('https://www.alborsaanews.com/feed', 'جريدة البورصة', 'markets', 0),
    ('https://www.amwalalghad.com/feed/', 'أموال الغد', 'markets', 0),
    ('https://sa.investing.com/rss/news_14.rss', 'إنفستنج عربي — اقتصاد', 'markets', 0),
    ('https://www.skynewsarabia.com/rss', 'سكاي نيوز عربية', 'world', 0),
    ('https://feeds.bbci.co.uk/arabic/rss.xml', 'BBC عربي', 'world', 0),
    ('https://www.aljazeera.net/rss', 'الجزيرة نت', 'world', 0),
    ('https://www.france24.com/ar/rss', 'فرانس 24', 'world', 0),
    ('https://arabi21.com/feed', 'عربي 21', 'world', 0),
    ('https://arabic.cnn.com/api/v1/rss/rss.xml', 'CNN عربية', 'world', 0),
    ('https://rss.dw.com/rdf/rss-ar-all', 'DW عربية', 'world', 0),
    ('https://arabic.rt.com/rss/', 'RT عربية', 'world', 0),
    ('https://aawsat.com/feed', 'الشرق الأوسط', 'world', 0),
    ('https://www.shorouknews.com/upload/rss/', 'الشروق', 'egypt', 0),
    ('https://www.almasryalyoum.com/rss/', 'المصري اليوم', 'egypt', 0),
    ('https://www.elbalad.news/rss.aspx', 'صدى البلد', 'egypt', 0),
    ('https://www.masrawy.com/rss', 'مصراوي', 'egypt', 0),
    ('https://www.vetogate.com/rss', 'فيتو', 'egypt', -2),
    # (٢/١ — طلب الأب) تغطية مصرية بعد نص الليل: القاهرة 24 بيغطي حوادث ومحافظات طول الليل
    # (٣٠ بند في الفيد، أحدث بند ٠١:٥٧ القاهرة بعد تصحيح +٢ ساعة اللي الفيد بيبعتها)
    ('https://www.cairo24.com/rss.aspx', 'القاهرة 24', 'egypt', -2),
    ('https://madamasr.com/ar/feed/', 'مدى مصر', 'egypt', 0),
    ('https://www.elbalad.news/rss.aspx?cat=1', 'صدى البلد — كل الأخبار', 'egypt', 0),
    ('https://www.almasryalyoum.com/rss/accidents', 'المصري اليوم — حوادث', 'egypt', 0),
    ('https://arabic.rt.com/rss/sport/', 'RT عربية رياضة', 'sport', 0),
    ('https://www.france24.com/ar/sport/rss', 'فرانس 24 رياضة', 'sport', 0),
    ('https://aawsat.com/feed/sport', 'الشرق الأوسط رياضة', 'sport', 0),
    ('https://www.alhurra.com/rss', 'الحرة', 'world', 0),
    ('https://news.un.org/feed/subscribe/ar/news/all/rss.xml', 'أخبار الأمم المتحدة', 'world', 0),
    ('https://sa.investing.com/rss/news_25.rss', 'إنفستنج عربي — أسواق', 'markets', 0),
    ('https://feeds.bbci.co.uk/arabic/business/rss.xml', 'BBC عربي — اقتصاد', 'markets', 0),
    ('https://aawsat.com/feed/economy', 'الشرق الأوسط — اقتصاد', 'markets', 0),
    ('https://rss.dw.com/rdf/rss-ar-bus', 'DW عربية — اقتصاد', 'markets', 0),
    # (١/١) اليوم السابع والعربية وفي الجول اترفضوا: 503/403 من شبكتنا — مش بنضيف فيد ميت
    ('https://www.elbalad.news/rss.aspx?cat=2', 'صدى البلد — قسم 2', 'egypt', -2),
    ('https://www.elbalad.news/rss.aspx?cat=3', 'صدى البلد — قسم 3', 'egypt', -2),
    ('https://www.elbalad.news/rss.aspx?cat=4', 'صدى البلد — قسم 4', 'egypt', -2),
    ('https://www.elbalad.news/rss.aspx?cat=5', 'صدى البلد — قسم 5', 'egypt', -2),
    ('https://www.elbalad.news/rss.aspx?cat=6', 'صدى البلد — قسم 6', 'egypt', 0),
]
# (٢/١ — قرار الأب) ممنوع محتوى الحشو في أي تاب: أبراج · حظك اليوم · هل تعلم · منوعات ·
# فن ومشاهير. التوقعات مسموحة في تاب الطقس بس (توقعات جوية بمصدر).
FILLER = re.compile(r"أبراج|الأبراج|حظك اليوم|حظك|برج (?:الحمل|الثور|الجوزاء|السرطان|الأسد|العذراء|الميزان|العقرب|القوس|الجدي|الدلو|الحوت)|هل تعلم|منوعات|فنانات|فنانين|مشاهير|مسلسلات|أفلام|فيلم جديد|أغنية جديدة|مهرجان")
SKIP = re.compile(r"رياضة|الأهلي|الزمالك|مباراة|الدوري|لاعب|مصارعة|فيلم|مسلسل|مهرجان|مطرب|أغنية|تلاوة|مشاهير|خطوبة|أولمبية|منتخب|كأس|بيراميدز|الأبطال|الهلال السوداني|لاتسيو|روما|الدوري الإيطالي|جاسبريني|سباق|ماراثون|الأولمبياد|ميدالية|أولمبياد|رونالدو|ميسي")

SPORT_KW = re.compile(r"رياضة|رياضي|الأهلي|الزمالك|بيراميدز|المصري|إنبي|سموحة|المقاولون|الاتحاد|الإسماعيلي|الجونة|سيراميكا|فاركو|طلائع|غزل المحلة|البنك الأهلي|زد|مودرن|بتروجت|مباراة|مباريات|الدوري|لاعب|لاعبين|منتخب|كأس|هدف|أهداف|ملعب|الحكم|تدريب|انتقال|صفقة|أولمبياد|الأولمبية|دوري أبطال|كأس العالم|ميسي|رونالدو|صلاح|كرة القدم|كرة السلة|كرة اليد|تنس|سباحة|ملاكمة|مصارعة|فيفا|كاف|يويفا|تشيلسي|ريال مدريد|برشلونة|ليفربول|مانشستر|يوفنتوس|إنتر|ميلان|بايرن|باريس سان جيرمان|الهلال|النصر|الاتحاد السعودي|الأهلي السعودي|الترجي|الوداد|الرجاء|السوبر|الترتيب|هدافين|إصابة|بطولة|فريق|منتخبات")
# كلمات المال: لو العنوان مالي، مينفعش يتحول لرياضة حتى لو فيه «الأهلي» أو «الاتحاد» (بنك مش نادي)
SPORT_STRONG = re.compile(r"مباراة|مباريات|الدوري|كأس|منتخب|هداف|هدافين|ملعب|الحكم|دوري أبطال|كرة القدم|كرة السلة|كرة اليد|تنس|سباحة|ملاكمة|فيفا|كاف|يويفا|تشيلسي|ريال مدريد|برشلونة|ليفربول|مانشستر|يوفنتوس|ميلان|بايرن|باريس سان جيرمان|بيراميدز|الزمالك|الأهلي لكرة|لاعب كرة|لاعبين|انتقالات|إصابة|بطولة|أولمبياد|الأولمبية|الهلال السوداني|الترجي|الوداد|الرجاء")
NOT_SPORT = re.compile(r"تموين|بنزين|سولار|أسطوانات|محطة وقود|وقود|ضبط|وزارة|مباحث|رقابة|أسعار|سعر|الدولار|العملات|الذهب|عيار|الصاغة|بورصة|الأسهم|المؤشر|التضخم|الفائدة|المركزي|قرض|تمويل|إيرادات|مليار|مليون دولار")
MONEY_KW = re.compile(r"سعر الدولار|الدولار|العملات|العملة|الجنيه|البنوك|بنوك|بورصة|الذهب|عيار|الصاغة|الأسهم|المؤشر|التضخم|الفائدة|المركزي|قرض|تمويل|إيرادات|مليار|مليون دولار")
EGYPT_OUTLETS = {"الشروق", "المصري اليوم", "صدى البلد", "فيتو", "مصراوي", "القاهرة 24", "مدى مصر",
                 "اليوم السابع", "الأهرام", "البوابة نيوز", "جريدة المال", "مباشر", "بنكي", "حابي",
                 "أموال الغد", "الوطن", "دار الهلال", "سي نيوز", "المال", "الأخبار المسائى"}
MAX_PER_SOURCE = 4
EGYPT_MAX_PER_SOURCE = 6   # (٢/١ — قرار الأب) تغطية مصرية داخلية أوسع          # أقصى عدد أخبار من نفس المصدر في التاب الواحد (كان 3 — الفيدات بقت أغزر)
MAJOR = {"اليوم السابع": 3, "الشروق": 3, "الأهرام": 3, "المصري اليوم": 3, "سكاي نيوز عربية": 3,
         "BBC عربي": 3, "الجزيرة نت": 3, "فرانس 24": 3, "جريدة البورصة": 3, "جريدة المال": 3,
         "العربية": 2, "الشرق الأوسط": 2, "الوطن": 2, "مدى مصر": 2}
IMPORTANT = ("حكومة", "رئيس", "قرار", "البنك المركزي", "الدولار", "الذهب", "البورصة", "اتفاق",
             "وقف إطلاق النار", "غزة", "أسعار", "تعويم", "الموازنة", "ضريبة", "جمارك", "النفط",
             "أوبك", "ترامب", "الصين", "حرب", "إيران", "السودان", "الطقس", "زلزال", "إضراب")
BREAK_WORDS = ("عاجل", "قصف", "يقصف", "غارة", "غارات", "تفجير", "انفجار", "سقوط قتلى", "مقتل",
               "قتيل", "قتلى", "إطلاق نار", "هجوم", "اقتحام", "انهيار", "حريق", "غرق", "إقالة",
               "استقالة", "تعويم", "رفع الفائدة", "خفض الفائدة", "إفلاس", "توقف", "إضراب",
               "حالة طوارئ", "زلزال", "فيضان", "تحذير عاجل", "بيان عاجل", "وفاة", "انقلاب",
               "قرار جمهوري", "وقف إطلاق النار")
SRC_MAP = [("اليوم السابع", "اليوم السابع"), ("youm7", "اليوم السابع"), ("الشروق", "الشروق"),
           ("shorouk", "الشروق"), ("الأهرام", "الأهرام"), ("ahram", "الأهرام"),
           ("المصري اليوم", "المصري اليوم"), ("almasryalyoum", "المصري اليوم"),
           ("سكاي", "سكاي نيوز عربية"), ("skynews", "سكاي نيوز عربية"), ("BBC", "BBC عربي"),
           ("بي بي سي", "BBC عربي"), ("الجزيرة", "الجزيرة نت"), ("aljazeera", "الجزيرة نت"),
           ("فرانس", "فرانس 24"), ("france24", "فرانس 24"), ("البورصة", "جريدة البورصة"),
           ("alborsa", "جريدة البورصة"), ("المال", "جريدة المال"), ("almal", "جريدة المال"),
           ("فيتو", "فيتو"), ("vetogate", "فيتو"), ("صدى البلد", "صدى البلد"), ("elbalad", "صدى البلد"),
           ("مدى مصر", "مدى مصر"), ("madamasr", "مدى مصر"), ("مصراوي", "مصراوي"), ("masrawy", "مصراوي"),
           ("العربية", "العربية"), ("alarabiya", "العربية"), ("DW", "DW عربية"), ("CNN", "CNN عربية"),
           ("العربي الجديد", "العربي الجديد"), ("alaraby", "العربي الجديد"), ("الشرق الأوسط", "الشرق الأوسط"),
           ("aawsat", "الشرق الأوسط"), ("أموال الغد", "أموال الغد"), ("enterprise", "إنتربرايز")]

OFFICIAL_HINT = ("وزارة", "البنك المركزي", "الحكومة", "مجلس الوزراء", "البرلمان", "الأمم المتحدة",
                 "الجيش", "الشرطة", "النيابة", "الرئاسة", "السيسي", "منظمة الصحة", "الفاو", "أوتشا")
DISASTER_HINT = ("قتلى", "قتيل", "مصاب", "وفيات", "ضحايا", "انهيار", "غرق", "حريق كبير", "زلزال", "فيضان")

# كلمات العجلة الخاصة بكل تاب — بنفس درجة الجدية بتاعة كلمات مصر، مش أوسع منها.
# الكلمة لوحدها مش كفاية: لازم معاها دليل جدية (رقم/جهة رسمية/كارثة) زي القاعدة الأصلية.
TAB_BREAK_WORDS = {
    # (٣١/١٢ — طلب إيهاب) شريط عاجل لتاب مصر: أحداث داخلية حقيقية مش أخبار بروتوكول
    "egypt": ("قرار", "قرار جمهوري", "قرار وزاري", "حكم", "حبس", "القبض", "ضبط", "إصابة", "وفيات",
              "ارتفاع", "زيادة", "انخفاض", "غلق", "إغلاق", "إقالة", "تعيين", "تحذير", "إخلاء",
              "توقف", "تعطيل", "أزمة", "شكوى", "تحقيق", "مذكرة", "إحالة", "تجديد حبس"),
    "markets": ("تعليق التداول", "وقف التداول", "انهيار", "هبوط حاد", "قفزة", "قياسي",
                "أعلى مستوى", "أدنى مستوى", "تعويم", "رفع الفائدة", "خفض الفائدة", "إفلاس",
                "تخلف عن السداد", "وقف الضخ", "توقف الإنتاج", "استهداف", "حظر", "رسوم جمركية"),
    "global": ("انهيار", "هبوط حاد", "قفزة", "قياسي", "أعلى مستوى", "أدنى مستوى",
               "رفع الفائدة", "خفض الفائدة", "إفلاس", "تخلف عن السداد", "رسوم جمركية", "حظر"),
    "stocks": ("تعليق التداول", "وقف التداول", "إيقاف التداول", "انهيار", "هبوط حاد", "قفزة",
               "إفلاس", "شطب", "الشطب الاختياري", "استحواذ", "تخارج", "غرامة", "تراجع حاد"),
    "sport": ("إقالة", "استقالة", "اعتزال", "إيقاف", "وفاة", "خروج من البطولة"),
    "weather": ("عاصفة", "سيول", "أمطار غزيرة", "إغلاق الموانئ", "إلغاء الرحلات", "موجة حارة"),
}



# (٣١/١٢ — طلب إيهاب) النشرة/التحليل مش عاجل أبدًا، و«عاجل» = واقعة صلبة في آخر ٦ ساعات
NEWSLETTER_N = ('نشرة', 'تحليل', 'توقعات', 'حصاد', 'ملخص الأسبوع', 'أبرز ما حدث', 'قراءة في',
                'ماذا ينتظر', 'عام سعيد', 'استعدادات العام الجديد', 'مؤشرات العام', 'تقرير أسبوعي',
                'الأسواق الأسبوعية', 'افتتاحية', 'المشهد الاقتصادي', 'في سطور', 'بالأرقام')
HARD_EVENT_N = ('انفجار', 'حريق', 'وفاة', 'توفي', 'مصرع', 'حادث', 'القبض', 'ضبط', 'حكم', 'حبس',
                'قرار جمهوري', 'قرار وزاري', 'إيقاف', 'تعويم', 'تعطل', 'انقطاع', 'إغلاق', 'غلق',
                'إخلاء', 'إصابة', 'مصابين', 'قتلى', 'مقتل', 'استقالة', 'إقالة', 'توقف', 'سيول',
                'زلزال', 'غرق', 'اشتعال', 'تصادم', 'انهيار')
# (٣١/١٢) «خفض/رفع/زيادة/انخفاض» مش واقعة صلبة — دي كلمات تحليل وبتظهر في النشرات، فمش بتكسر قاعدة النشرة


def _kw_rx(words):
    import re as _re
    return _re.compile('|'.join(r'(?<!\w)%s(?!\w)' % _re.escape(w) for w in words))


# (٣١/١٢) مطابقة بحدود كلمة: «لتوفيق» مش «توفي»، و«الخفض» مش «خفض» جوه كلمة تانية
HARD_RX = _kw_rx(HARD_EVENT_N)
NEWS_RX = _kw_rx(NEWSLETTER_N)


def is_newsletter(title):
    t = (title or '')
    if HARD_RX.search(t):
        return False
    return bool(NEWS_RX.search(t))

def is_breaking(title, summary, hours, tab=""):
    """عاجل بشرطين: كلمة عاجلة (عامة أو خاصة بالتاب) + دليل جدية (رقم كبير أو جهة رسمية أو كارثة)."""
    hay = (title or "") + " " + (summary or "")
    if is_newsletter(title):
        return False
    words = BREAK_WORDS + TAB_BREAK_WORDS.get(tab or "", ()) + HARD_EVENT_N
    if not any(w in (title or "") for w in words):
        return False
    if hours >= 6:          # (٣١/١٢) «عاجل» آخر ٦ ساعات بس
        return False
    serious = bool(re.search(r"\d{2,}", hay)) or any(k in hay for k in OFFICIAL_HINT) or any(k in hay for k in DISASTER_HINT)
    return serious


# (٣٠/١٢) حشو رياضي بيدخل فيد العاجل: تشكيل الفرق، مواعيد، بث مباشر.
# ده مش عاجل، وطلع منه إشعار «عاجل: تشكيل مانشستر يونايتد» ٢٠:٣٤.
_BRK_FILLER = ("تشكيل", "التشكيل", "قائمة الفريق", "موعد مباراة", "بث مباشر",
               "نتيجة مباراة", "ملخص مباراة", "ترتيب الدوري", "هدافي")
_BRK_REAL = ("حكومة", "وزارة", "مجلس", "انتخابات", "برلمان", "الوزراء")


def _brk_filler(title):
    t = title or ""
    if any(k in t for k in _BRK_REAL):
        return False
    return any(w in t for w in _BRK_FILLER)


def _brk_key(t):
    """مفتاح مقارنة عناوين العاجل: حروف وأرقام من غير تشكيل ولا ترقيم."""
    t = re.sub(r"[\u064B-\u0652\u0640]", "", t or "")
    t = re.sub(r"[^\u0600-\u06FFA-Za-z0-9 ]", " ", t)
    t = re.sub(r"\d+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _brk_same(a, b):
    """نفس الواقعة؟ تشابه كلمات كفاية (بدون أرقام) — نفس روح فلتر التكرار بتاع الإشعارات."""
    wa = set(_brk_key(a).split())
    wb = set(_brk_key(b).split())
    if len(wa) < 3 or len(wb) < 3:
        return False
    inter = wa & wb
    if len(inter) < 3:
        return False
    return len(inter) / float(len(wa | wb)) >= 0.45 or len(inter) / float(min(len(wa), len(wb))) >= 0.6


def merge_breaking(items):
    """بند واحد لكل واقعة: نفس الخبر من تابين يطلع مرة واحدة ومعاه التابين."""
    out = []
    for it in items:
        hit = None
        for e in out:
            if _brk_same(e.get("title") or "", it.get("title") or ""):
                hit = e
                break
        if hit is None:
            e = dict(it)
            e["tabs"] = [it["tab"]] if it.get("tab") else []
            out.append(e)
        else:
            t = it.get("tab")
            if t and t not in hit["tabs"]:
                hit["tabs"].append(t)
    return out



def get(u, data=None, hdrs=None, timeout=12):
    h = dict(UA); h.update(hdrs or {})
    return urllib.request.urlopen(urllib.request.Request(u, data=data, headers=h), timeout=timeout).read().decode("utf-8", "ignore")


def get_hard(u, timeout=10):
    """نفس get لكن بسقف زمني صارم: السيرفرات اللي بتبعت الرد ببطء (chunked) ميقدراش يعلّق الدورة."""
    import threading
    box = {}

    def _run():
        try:
            box["d"] = get(u, timeout=timeout)
        except Exception:
            box["d"] = ""

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    t.join(timeout + 3)
    return box.get("d", "")


EMOJI_RE = re.compile(
    "["
    "\U0001F000-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\U0001F1E6-\U0001F1FF"
    "\U00002B00-\U00002BFF"
    "\U00002190-\U000021FF"
    "\U0000FE00-\U0000FE0F"
    "\U0000200D"
    "\U000024C2-\U0001F251"
    "]+",
    flags=re.UNICODE)


def strip_emoji(t):
    return re.sub(r"\s{2,}", " ", EMOJI_RE.sub(" ", t or "")).strip()


BAD_RE = re.compile(r"<|href=|&amp;|&gt;|&lt;|target=|class=|src=", re.I)


TRACK_KEYS = ("at_", "utm_", "ocid", "cmp", "ns_", "ito", "fbclid", "gclid", "ref_", "xtor")


def fix_url(u):
    """ينضف الرابط: يشيل المسافات وبارامترات التتبع، ويرجّع '' لو مش صالح."""
    u = (u or "").strip().replace("\n", "").replace("\t", "").replace("\r", "")
    if not u:
        return ""
    p = urllib.parse.urlsplit(u)
    if not p.scheme.startswith("http") or not p.netloc:
        return ""
    q = [(k, v) for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True)
         if not k.lower().startswith(TRACK_KEYS)]
    query = urllib.parse.urlencode(q, quote_via=urllib.parse.quote)
    path = urllib.parse.quote(urllib.parse.unquote(p.path), safe="/%:@!$&'()*+,;=~-._")
    return urllib.parse.urlunsplit((p.scheme, p.netloc, path, query, ""))


def clean(s):
    """تنضيف كامل: فك entities ثم شيل الوسوم ثم فك تاني ثم شيل بقايا الأكواد."""
    s = s or ""
    for _ in range(2):
        s = html.unescape(s)
        s = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", s)
        s = re.sub(r"<[^>]*>", " ", s)
    s = re.sub(r"(?i)\b(href|src|target|rel|class|style)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", " ", s)
    s = re.sub(r"(?i)\b(a|img|div|span|p|br)\s*/?\s*>", " ", s)
    s = re.sub(r"&[a-z#0-9]{2,8};?", " ", s, flags=re.I)
    s = EMOJI_RE.sub(" ", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def is_dirty(t):
    return bool(BAD_RE.search(t or ""))


def parse_rss(b):
    out = []
    for m in re.finditer(r"<item\b(.*?)</item>", b, re.S | re.I):
        blk = m.group(1)
        def g(tag):
            mm = re.search(r"<%s[^>]*>(.*?)</%s>" % (tag, tag), blk, re.S | re.I)
            if not mm: return ""
            v = mm.group(1); c = re.search(r"<!\[CDATA\[(.*?)\]\]>", v, re.S)
            return clean(c.group(1) if c else v)
        try: dt = email.utils.parsedate_to_datetime(g("pubDate"))
        except Exception: dt = None
        sm = re.search(r"<source[^>]*>(.*?)</source>", blk, re.S)
        if g("link"):
            out.append({"title": g("title"), "url": fix_url(g("link")), "desc": g("description")[:400],
                        "pub": dt, "src": clean(sm.group(1)) if sm else ""})
    return out


def decode(u):
    try:
        b = get(u)
        sg = re.search(r'data-n-a-sg="([^"]+)"', b); ts = re.search(r'data-n-a-ts="([^"]+)"', b)
        if not (sg and ts): return None
        art = u.split("/articles/")[1].split("?")[0]
        inner = '["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],"X","X",1,[1,1,1],1,1,null,0,0,null,0],"%s",%s,"%s"]' % (art, ts.group(1), sg.group(1))
        payload = "f.req=" + urllib.parse.quote(json.dumps([[["Fbv4je", inner]]]))
        r = get("https://news.google.com/_/DotsSplashUi/data/batchexecute", data=payload.encode(),
                hdrs={"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
        m = re.search(r'(https?://(?!news\.google)[^\\"]+)', r)
        return m.group(1) if m else None
    except Exception:
        return None


_JINA_BUDGET = [120]


def article_page(u, title=""):
    """(نص الخبر, صورة og:image) من صفحة المصدر. بيرجع "" لو الصفحة فيها أكتر من خبر."""
    try:
        b = get_hard(u)
        img = ""
        mimg = (re.search(r'(?is)<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', b)
                or re.search(r'(?is)<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', b)
                or re.search(r'(?is)<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)', b))
        if mimg:
            img = html.unescape(mimg.group(1)).strip()
            if img.startswith("//"):
                img = "https:" + img
            if not img.startswith("http"):
                img = ""
        body = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", b)
        # وصف الصفحة الرسمي: مصدر نص قصير متصل بالخبر لما الاستخراج يتم رفضه
        _md = (re.search(r'(?is)<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)', b)
               or re.search(r'(?is)<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)', b))
        mdesc = clean(html.unescape(_md.group(1))) if _md else ""
        if len(mdesc) < 60:
            mdesc = ""
        m = (re.search(r"(?is)<article[^>]*>(.*?)</article>", body)
             or re.search(r'(?is)<div[^>]+class="[^"]*(?:article-body|articleBody|post-content|entry-content|story-body|article__body|content-body|news-article)[^"]*"[^>]*>(.*?)</div>', body))
        blk = m.group(1) if m else body
        # استخراج مدمج (أكتر من عنوان) أو بيبدأ بعنوان تاني = صفحة قوايم → نرفض الاستخراج كله
        hs = [clean(h) for h in re.findall(r"(?is)<h[123][^>]*>(.*?)</h[123]>", blk)]
        hs = [h for h in hs if len(h) > 8]
        tw = _words(title) if title else set()
        # عنوان خبر تاني = طويل ومش متصل بعنوان الخبر (العناوين الفرعية قصيرة ومش مقياس)
        untied = [h for h in hs if tw and len(h) > 25 and not (_words(h) & tw)]
        if len(untied) >= 2:
            return mdesc, img
        if hs and tw and not (_words(hs[0]) & tw) and len(untied) >= 1 and len(hs) >= 3:
            return mdesc, img
        ps = re.findall(r"(?is)<p[^>]*>(.*?)</p>", blk)
        out, seen = [], set()
        for x in ps:
            t = clean(x)
            if len(t) <= 40 or _looks_nav(t):
                continue
            k = re.sub(r"\W+", "", t)[:60]
            if k in seen:
                continue          # تعليق صورة مكرر حرفيًا
            seen.add(k)
            out.append(t)
        txt = "\n".join(out)
        # (٢/١ — قرار الأب: تاب مصر ميوقفش) لو الاستخراج المباشر طلع فقير، بنجيب نص الصفحة
        # من قارئ عام (r.jina.ai) — المواقع المصرية بترفض طلباتنا المباشرة كتير.
        if len(txt) < 220 and _JINA_BUDGET[0] > 0:
            _JINA_BUDGET[0] -= 1
            jt = _jina_page(u, title)
            if len(jt) > len(txt):
                txt = jt
        return (txt or mdesc), img
    except Exception:
        return "", ""


def _jina_page(u, title=""):
    """نص الصفحة من قارئ عام (r.jina.ai) — للمواقع اللي بترفض طلباتنا المباشرة (403/503).
    بيرجع "" لو الصفحة طلعت قايمة أخبار مش خبر واحد."""
    j = ""
    for _a in (0, 1):
        try:
            j = get("https://r.jina.ai/" + u, timeout=15)
        except Exception:
            j = ""
        if len(j) > 400:
            break
        if _a == 0 and ("429" in j or "Too Many" in j or "rate" in j.lower()):
            time.sleep(3)      # 429 من القارئ المجاني بس — مش على أي فشل، عشان الدورة متبطأش
            continue
        break
    if not j:
        return ""
    j = j.split("Markdown Content:", 1)[-1]
    paras = [clean(x) for x in re.split(r"\n{2,}", j)]
    paras = [x for x in paras if len(x) > 60 and not _looks_nav(x)]
    tw = _words(title) if title else set()
    if tw:
        # ٤ سطور أو أكتر من غير أي كلمة من عنوان الخبر = صفحة قوايم، مش الخبر
        heads = [x for x in paras[:14] if len(x) < 140 and not (_words(x) & tw)]
        if len(heads) >= 4:
            return ""
    return "\n".join(paras[:12])


_DEEP_BUDGET = [18]


def deep_egypt(items):
    """(٢/١ — طلب الأب: ٥–١٠ بنود مصرية كل ساعة) البوابة بتشيل بنود مصر لأن نصها قصير،
    مش لأنها وحشة. قبل البوابة بنجيب نص الصفحة للبنود القصيرة بس (الأقصر الأول، ميزانية ١٨ طلب)
    بدل ما التاب ينزل لـ٥ بنود."""
    try:
        import layer_gate as _lg
    except Exception:
        return 0
    need = []
    for it in items:
        if it.get("tab") != "egypt":
            continue
        det = (it.get("details") or "").strip()
        if len(det) >= _lg.MIN_CHARS and len(_lg.sents(det)) >= _lg.MIN_SENTS:
            continue
        u = it.get("url") or ""
        if not u or "news.google.com" in u:
            continue
        need.append(it)
    need.sort(key=lambda x: len(x.get("details") or ""))
    fixed = 0
    for it in need:
        if _DEEP_BUDGET[0] <= 0:
            break
        _DEEP_BUDGET[0] -= 1
        t = clean(_jina_page(it.get("url") or "", it.get("title") or ""))
        if len(t) > len(it.get("details") or "") + 80:
            it["details"] = t[:1400]
            fixed += 1
    if need:
        print("DEEP EGYPT: %d بند قصير · كمّلت %d · ميزانية فاضلة %d" % (
            len(need), fixed, _DEEP_BUDGET[0]), file=sys.stderr)
    return fixed


def article_text(u):
    return article_page(u)[0]


def summary_of(desc, title):
    d = desc or ""
    d = re.sub(r"^(قال|أكد|أعلن|أوضح)\s", r"\1 ", d)
    d = re.sub(r"\s*(المقال|The post).*$", "", d).strip()
    if len(d) < 30: d = title
    parts = re.split(r"(?<=[.!؟])\s+", d)
    s = " ".join(parts[:2])
    if len(s) > 700:
        try:
            import layer_gate as _lg
            s = _lg.whole(s, 700, 2) or s
        except Exception:
            s = s[:700]; s = s[:s.rfind(" ")]
    return s


NAV_BLOCK = re.compile(r"(الأكثر قراءة|الأكثر مشاهدة|اقرأ (أيضًا|ايضا|أيضا)|شاهد (أيضًا|ايضا)|قد يهمك|"
                         r"موضوعات ذات صلة|المزيد من|تابعنا|اشترك|تصوير|صورة أرشيفية|صور|فيديو|"
                         r"Getty|AFP|Reuters|Shutterstock|نشر في|آخر تحديث|حفظ المقال|شارك)")


def _looks_nav(t):
    """سطر من قايمة جانبية أو تعليق صورة — مش متن خبر."""
    t = (t or "").strip()
    if not t:
        return True
    if NAV_BLOCK.search(t):
        return True
    if len(t) < 60 and not re.search(r"[.!؟]$", t):
        return True          # عنوان قصير من غير نهاية جملة
    if t.count(":") >= 2:
        return True
    return False


def from_article(txt, title):
    """ملخص من نص الخبر نفسه، من غير تأليف."""
    if not txt or len(txt) < 80:
        return None
    # فقرات بس، ونبدأ من أول فقرة متصلة بالعنوان — بلوكات «الأكثر قراءة» وقوايم جانبية
    # وتعليقات الصور بتتشال قبل التوليد (٢٧/١٢: كانت بتطلّع شرح عن خبر تاني).
    paras = [x.strip() for x in re.split(r"\n+", txt) if x.strip()]
    tw = _words(title)
    start = None
    for i, x in enumerate(paras):
        if _looks_nav(x):
            continue
        if not tw or (_words(x) & tw):
            start = i
            break
    if start is None:
        return None
    parts = []
    for x in paras[start:]:
        if _looks_nav(x):
            break
        parts.extend([q for q in re.split(r"(?<=[.!؟])\s+", x) if q.strip()])
    s = ""
    for p in parts:
        if len(s) > 600:
            break
        if len(p) < 25:
            continue
        # جمل تمهيدية مش عن الخبر (تعليق صورة/سطر مقطوع) ما تبدأش الشرح
        if not s and tw and not (_words(p) & tw):
            continue
        s = (s + " " + p).strip()
    if len(s) < 60:
        return None
    if len(s) > 700:
        try:
            import layer_gate as _lg
            s = _lg.whole(s, 700, 2) or s
        except Exception:
            s = s[:700]; s = s[:s.rfind(" ")]
    return s


def norm_src(s):
    s = (s or "").strip()
    s = s.replace("©", " ")
    s = re.sub(r"/\s*أرشيف.*$", "", s)
    s = re.sub(r"\s+", " ", s).strip(" /-–")
    low = s.lower()
    for k, v in SRC_MAP:
        if k.lower() in low:
            return v
    return s


def score_of(c):
    src = norm_src(c.get("src"))
    s = MAJOR.get(src, 1) * 3.0
    pub = c.get("pub")
    if pub:
        if pub.tzinfo is None:
            pub = pub.replace(tzinfo=datetime.timezone.utc)
        age = (NOW - pub.astimezone(CAIRO)).total_seconds() / 3600.0
        s += max(0.0, 16.0 - age) / 2.0
    if any(k in c.get("title", "") for k in IMPORTANT):
        s += 4.0
    s += c.get("off", 0)
    return s


NAV_MARKERS = ("الرئيسية", "فيديو", "فيديوهات", "المزيد", "منتدى القراء", "تواصل معنا",
               "برنامج عضوية", "الأقسام", "صدر الصورة", "مقالات الكتاب", "ألبومات")

BOT_MARKERS = ("captcha", "you are a bot", "unblock", "access denied", "enable javascript",
               "just a moment", "checking your browser", "request unsuccessful", "403 forbidden")


def _related(a, b):
    """تشابه تقريبي بين مجموعتي كلمات (جذور عربية بتختلف في اللواحق)."""
    for x in a:
        if x in b:
            return True
        for y in b:
            if len(x) >= 4 and len(y) >= 4 and x[:4] == y[:4]:
                return True
    return False


def bad_url(u):
    """رابط مكسور أو صفحة عرض عامة من غير معرّف خبر."""
    u = (u or "").strip()
    if not u.startswith("http"):
        return True
    try:
        p = urllib.parse.urlsplit(u)
    except Exception:
        return True
    if not p.netloc or not p.path.strip("/"):
        return True
    q = urllib.parse.parse_qs(p.query, keep_blank_values=True)
    if p.query and not any(v and v[0].strip() for v in q.values()):
        return True   # زي view.aspx?cdate — باراميتر من غير قيمة
    return False


def is_junk_summary(summ, title):
    """بيرفض الملخصات اللي طلعت قوائم تنقّل أو تكرار للعنوان."""
    s = re.sub(r"\s+", " ", summ or "").strip()
    t = re.sub(r"\s+", " ", title or "").strip()
    if len(s) < 30:
        return True
    if t and t in s and len(s) - len(t) < 20:
        return True
    hits = sum(1 for m in NAV_MARKERS if m in s)
    if hits >= 2:
        return True
    low = s.lower()
    if any(m in low for m in BOT_MARKERS):
        return True
    # ملخص مالوش أي كلمة مشتركة مع العنوان = ملخص خبر تاني (باج ربط)
    tw = _words(t); sw = _words(s)
    if len(tw) >= 3 and sw and not _related(tw, sw):
        return True
    return False

AR_STOP = set("""في من على عن إلى الى مع هذا هذه ذلك التي الذي اللي بعد قبل بين كل بعض غير حيث كما لكن أو ثم قد كان كانت يكون هناك وهو وهي ما لا أن إن هو هي هم اللي ده دي""".split())


def _norm(w):
    w = w.strip("ـ")
    if w.startswith("ال") and len(w) > 4:
        w = w[2:]
    if w.endswith("ات") and len(w) > 5:
        w = w[:-2]
    if w.endswith("ة") and len(w) > 3:
        w = w[:-1]
    return w


def _words(t):
    return set(_norm(w) for w in re.findall(r"[\u0600-\u06FF]{3,}", t or "") if w not in AR_STOP)


def explain_matches(title, khulasa, dalala, summary=""):
    """بيرفض الشرح لو مفيش أي صلة بالعنوان ولا بالملخص (حماية من ربط شرح بخبر تاني)."""
    tw = _words(title)
    sw = _words(summary)
    ew = _words((khulasa or "") + " " + (dalala or ""))
    if not ew:
        return True
    if _related(tw, ew):
        return True
    return len(sw & ew) >= 2



WIDGET_PAT = [
    r"(?<=[A-Za-z0-9])\s*شارك\s*(?=[A-Za-z0-9]|$)",
    r"^\s*شارك\s+(?=[A-Za-z])",
    r"\bPost to (?:X|Facebook|Twitter|WhatsApp|LinkedIn|Reddit|Telegram)\b",
    r"\bبريد إلكتروني\b", r"\(\s*[A-Za-z][A-Za-z0-9&.']*\s*\)",
    r"\bShare (?:on|via) (?:X|Facebook|Twitter|WhatsApp|LinkedIn)\b",
    r"\bتم نسخ الرابط\b", r"\bنسخ الرابط\b", r"\bانسخ الرابط\b",
    r"\bشارك على (?:X|فيسبوك|تويتر|واتساب|تلجرام)\b", r"\bشارك الخبر\b", r"\bشارك المقال\b",
    r"\bحفظ المقال\b", r"\bاقرأ (?:أيضًا|أيضا)\b.*$", r"\bاقرأ المزيد\b.*$",
]
CREDIT_WORDS = ("via", "photo", "getty", "afp", "reuters", "ap", "shutterstock", "post", "share",
                "facebook", "twitter", "whatsapp", "linkedin", "instagram", "x")


def _latin_runs(t):
    """مقاطع لاتينية متتالية (كلمتين أو أكتر) من غير أي حرف عربي."""
    return list(re.finditer(r"(?:[A-Za-z][A-Za-z&.'\-]*)(?:[\s/,|·]+[A-Za-z][A-Za-z&.'\-]*)+", t or ""))


def strip_widgets(s):
    """يشيل بقايا ويدجت المشاركة وتوقيعات المصورين/الوكالات اللي بتتسحب مع نص الخبر."""
    if not s:
        return s
    t = re.sub(r"\s+", " ", s).strip()
    for pat in WIDGET_PAT:
        t = re.sub(pat, " ", t, flags=re.I)
    # مقاطع لاتينية فيها علامة ويدجت أو وكالة (ARIS MESSINIS/AFP via / Post to X / Getty Images)
    for m in reversed(_latin_runs(t)):
        chunk = m.group(0)
        low = chunk.lower()
        toks = [w for w in re.split(r"[^A-Za-z]+", low) if w]
        if any(w in CREDIT_WORDS for w in toks) or chunk.count("/") >= 1:
            t = (t[:m.start()] + " " + t[m.end():]).strip()
    # توقيع في أول النص: مقطع لاتيني متصل بالبداية (اسم مصور/وكالة)
    m = re.match(r"^[\s\-–—:،.|/]*((?:[A-Za-z][A-Za-z&.'\-]*)(?:[\s/,|·]+[A-Za-z][A-Za-z&.'\-]*)+)[\s\-–—:،.|/]*", t)
    if m:
        t = t[m.end():].strip()
    t = re.sub(r"\s{2,}", " ", t).strip(" -–—:،|/")
    return t


def dejunk_summary(s, title):
    """Strip scraped site chrome (nav menus, reading-time, repeated headline) from a summary."""
    if not s:
        return s
    t = re.sub(r"\s+", " ", s).strip()
    if title:
        key = re.sub(r"[^\u0600-\u06FFA-Za-z0-9 ]", "", title)[:28].strip()
        if key:
            i = t.find(key)
            if i > 0:
                t = t[i + len(key):].lstrip(" :،.-–—")
    for pat in [r"^(متابعة متابع متابعة|متابعة|تابع)\s+",
                r"^\d+\s*دقيقة قراءة.*?(?=\S{20,})",
                r"^تاريخ النشر[^0-9]*[\d:,\s年月]+(?:ص|م|AM|PM)?\s*",
                r"^(GST|EET|CET)\s+",
                r"^ابحث آخر الأخبار.*?الرئيسية\s+",
                r"^حفظ شارِكْ.*?وقت القراءة[^ ]*\s*"]:
        t = re.sub(pat, "", t).strip()
    if re.match(r"^(الرئيسية|أخبار|أسواق المال|منوعات)\s", t) and len(t) > 80:
        m = re.search(r"[.؟!]\s", t)
        if m:
            t = t[m.end():].strip()
    t = strip_widgets(t)
    return t.strip()

DROP_REASONS = {}

def _drop(why):
    DROP_REASONS[why] = DROP_REASONS.get(why, 0) + 1
    return None


def diff_drops(tag, before, after):
    """(٢/١ — تقرير الأب ١٠:٤٣) لوج لكل بند بيتشال من الفيد: المرحلة + التاب + العنوان.
    عشان نعرف مين شال إيه بدل التخمين."""
    _a = {(x.get("url") or "").split("#")[0] for x in after}
    for x in before:
        u = (x.get("url") or "").split("#")[0]
        if u and u in _a:
            continue
        print("DROP[%s] %s | %s | %s" % (tag, x.get("tab") or "-",
                                         (x.get("title") or "")[:70], x.get("source") or ""),
              file=sys.stderr)


def build_item(c, curated):
    url = fix_url(c["url"])
    if not url:
        return _drop("nourl")
    if c.get("google"):
        d = decode(url)
        if d:
            url = d
        # fallback: لو فكّ لينك جوجل فشل (429/تهدئة) منرميش الخبر — بنكمّل بلينك جوجل نفسه،
        # وهو بيفتح على الخبر في المتصفح. قبل كده كان بيرجع None فالدورة تطلع رقيقة في صمت.

    if bad_url(url):
        return _drop("badurl")
    title = c["title"].split(" - ")[0].strip()
    if len(title) > 135:
        title = title[:135]
        title = title[:title.rfind(" ")] + "…"
    dt = c["pub"]
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    dt = dt + datetime.timedelta(hours=c.get("off", 0))
    dt = dt.astimezone(CAIRO)
    if dt > NOW + datetime.timedelta(minutes=5):
        dt = NOW - datetime.timedelta(minutes=5)
    cur = curated.get(url, {})
    if not (cur.get("khulasa") and cur.get("dalala")):
        tkey = "t:" + re.sub(r"[^؀-ۿA-Za-z0-9]", "", title)[:45]
        if curated.get(tkey):
            cur = dict(cur, **curated[tkey])
    art_text, art_img = article_page(url, title)
    summ = clean(cur.get("summary") or "")
    if not summ:
        for cand in (clean(from_article(art_text, title) or ""), clean(summary_of(c["desc"], title) or "")):
            if cand and not is_junk_summary(cand, title):
                summ = cand
                break
    fresh_hours = (NOW - dt).total_seconds() / 3600.0
    # سقف عمر الأخبار: أي خبر أقدم من 72 ساعة مينشرش — عشان خبر قديم ما يظهرش كأنه جديد.
    # المواعيد والنتايج والأرقام مش بتتحسب هنا (ليها مصادرها ومواعيدها الخاصة).
    if fresh_hours > MAX_AGE_HOURS:
        return _drop("old")
    breaking = is_breaking(c["title"], summ or c.get("desc") or "", fresh_hours, c["tab"])
    title = clean(title)
    summ = clean(dejunk_summary(summ, title))
    if is_dirty(title) or is_dirty(summ) or not title:
        return _drop("dirty")          # نص مكسور ما ينشرش
    # (٣١/١٢ — طلب الأب) بند من غير أي محتوى (لا ملخص ولا نص مقال) مبياخدش مكان في التاب:
    # كان بيتاخد وبعدين البوابة ترميه، فتاب مصر ينزل من ٢٠ لـ١٠.
    if not summ and not (art_text or "").strip():
        return _drop("empty")
    kh = clean(cur.get("khulasa") or "")
    dl = clean(cur.get("dalala") or "")
    if (kh or dl) and not explain_matches(title, kh, dl, summ):
        print("explain mismatch dropped:", title[:50], file=sys.stderr)
        kh = ""
        dl = ""
    return {"tab": c["tab"], "title": title, "google": bool(c.get("google")),
            "summary": summ,
            "khulasa": kh,
            "dalala": dl,
            "pending_explain": (not (kh and dl)),
            "source": norm_src(c["src"]) or "مصادر أخرى",
            # (٣١/١٢ — طلب الأب) البند لازم يبقى له محتوى: لو نص المقال اتجاب، بنحطه
            # في التفاصيل بدل ما البوابة ترمي البند (كان بيحصل مع بنود صفحات الأقسام).
            "details": (clean(art_text)[:700] if art_text and len(clean(art_text)) > 120 else ""),
            "image": art_img,
            "url": url, "published": dt.isoformat(), "breaking": breaking}


ARCHIVE_MAX = 600
ARCHIVE_DAYS = 3


def url_key(u):
    k = (u or "").split("?")[0].split("#")[0].rstrip("/")
    k = re.sub(r"^https?://(www\.)?", "", k)
    return k


def update_archive(items):
    """يضيف أخبار الدورة على archive.json ويقصّه عند 3 أيام أو 1000 خبر."""
    path = os.path.join(HERE, "archive.json")
    old = []
    try:
        if os.path.exists(path):
            data = json.load(open(path, encoding="utf-8"))
            old = data.get("items", []) if isinstance(data, dict) else data
    except Exception as e:
        print("archive read fail", e, file=sys.stderr)
        old = []
    seen = {}
    for it in items + old:
        k = url_key(it.get("url"))
        if not k:
            continue
        prev = seen.get(k)
        if prev is None:
            seen[k] = it
        else:
            # النسخة اللي فيها شرح تفضل
            if (it.get("khulasa") and not prev.get("khulasa")):
                seen[k] = it
    merged = list(seen.values())
    merged.sort(key=lambda i: i.get("published", ""), reverse=True)
    cutoff = (NOW - datetime.timedelta(days=ARCHIVE_DAYS)).isoformat()
    merged = [i for i in merged if (i.get("published") or "") >= cutoff][:ARCHIVE_MAX]
    try:
        merged, _dropped = clean_data.clean_list(merged)
        json.dump({"updated_at": NOW.isoformat(), "count": len(merged), "items": merged},
                  open(path, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception as e:
        print("archive write fail", e, file=sys.stderr)
    return len(merged)



HIGHLIGHT_DAYS = 7
WEEK_POOL_DAYS = 8
WEEK_POOL_MAX = 3000
HIGHLIGHT_MAX = 70
HIGHLIGHT_PER_SOURCE = 6



EGY_HINT = ("مصر", "المصري", "الجنيه", "الحكومة", "الداخلية", "القاهرة", "الإسكندرية", "السيسي", "البرلمان", "الوزراء")
MONEY_HINT = ("ذهب", "دولار", "جنيه", "بورصة", "فائدة", "تضخم", "نفط", "سعر", "أسعار", "مؤشر", "استثمار", "بنك", "تمويل", "رسوم", "تعريفة", "شحن")
LOW_VALUE = ("استقبل", "وفد", "برقية", "تهنئة", "زيارة", "لقاء", "احتفال", "افتتاح", "تكريم", "يدشن", "يهنئ")
SIZE_HINT = ("قتل", "مقتل", "وفيات", "قتلى", "قرار", "اتفاق", "زيادة", "رفع", "خفض", "وقف", "إغلاق", "حرب", "قصف", "استقالة", "إعلان", "توقيع", "مذكرة")



TOPIC_MAP = (
    ("gold", ("ذهب", "عيار", "أونصة", "الاونصة", "فضة", "سبائك")),
    ("fx", ("الدولار", "الجنيه المصري", "سعر الصرف", "البنك المركزي", "الفائدة", "التضخم", "العملة الوطنية")),
    ("oil", ("نفط", "برميل", "أوبك", "غاز", "وقود", "بنزين", "سولار", "الطاقة", "الكهرباء", "هرمز")),
    ("stocks_dividends", ("توزيعات", "الأرباح النقدية", "كوبونات", "الكوبونات")),
    ("stocks_index", ("مؤشر", "EGX30", "EGX", "نقطة", "هبوط المؤشر", "تراجع جماعي")),
    ("stocks", ("البورصة", "الأسهم", "الاسهم", "سهم", "المساهمين")),
    ("gaza", ("غزة", "فلسطين", "إسرائيل", "اسرائيل", "حماس", "وقف إطلاق النار", "نازحين", "المساعدات")),
    ("iran", ("إيران", "ايران", "طهران")),
    ("usa", ("ترامب", "أميركا", "واشنطن", "الفيدرالي")),
    ("korea", ("كوريا", "كيم جونغ")),
    ("energy_subsidy", ("دعم", "الأسمدة", "الاسمنت", "المصانع", "فاتورة")),
    ("egypt_gov", ("الحكومة", "مجلس الوزراء", "البرلمان", "السيسي", "الوزراء", "قرار جمهوري")),
    ("health", ("الصحة", "مستشفى", "دواء", "مرض", "لقاح")),
    ("sport", ("مباراة", "منتخب", "الدوري", "لاعب")),
)


def topic_of(it):
    hay = ((it.get("title") or "") + " " + (it.get("summary") or "") + " " + (it.get("khulasa") or ""))
    for name, keys in TOPIC_MAP:
        if any(k in hay for k in keys):
            return name
    w = sorted(_words(it.get("title")))
    return ("w:" + w[0]) if w else ("u:" + (it.get("url") or ""))


def pick_top3(items, curated):
    """أهم 3 لكل قسم: حكم مركّب (وزن المصدر + الحداثة + أثر على مصر + أثر على فلوس المستثمر + حجم الحدث + منع التكرار)."""
    out = {}
    for tab in ("egypt", "world", "markets", "stocks"):
        pool = [i for i in items if i.get("tab") == tab]
        scored = []
        for it in pool:
            hay = (it.get("title") or "") + " " + (it.get("summary") or "") + " " + (it.get("khulasa") or "")
            score = MAJOR.get(it.get("source"), 1) * 3.0
            try:
                dt = datetime.datetime.fromisoformat(it["published"])
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=CAIRO)
                age_h = max(0.0, (NOW - dt.astimezone(CAIRO)).total_seconds() / 3600.0)
                score += max(0.0, 12.0 - age_h) / 2.0
            except Exception:
                pass
            if it.get("breaking"):
                score += 5.0
            if it.get("khulasa") and it.get("dalala"):
                score += 8.0          # الكارت لازم يبان فيه الشرح
            if tab == "egypt" and any(k in hay for k in EGY_HINT):
                score += 6.0
            if tab in ("markets", "stocks") and any(k in hay for k in MONEY_HINT):
                score += 6.0
            if tab == "world" and any(k in hay for k in ("مصر", "مصري", "الجنيه")):
                score += 4.0
            if any(k in hay for k in MONEY_HINT):
                score += 3.0
            if any(k in hay for k in SIZE_HINT):
                score += 3.0
            if any(k in (it.get("title") or "") for k in LOW_VALUE):
                score -= 7.0          # خبر بروتوكولي مش خبر أهم 3
            scored.append((score, it))
        scored.sort(key=lambda t: -t[0])
        picked, used, topics = [], [], []
        for score, it in scored:
            w = _words(it.get("title"))
            if any(len(w & u) >= 3 for u in used):
                continue
            if it.get("source") and any(p.get("source") == it.get("source") for p in picked):
                continue
            tp = topic_of(it)
            if tp in topics:
                continue                      # تنويع إجباري: موضوع واحد مرة واحدة
            picked.append(it); used.append(w); topics.append(tp)
            if len(picked) >= 3:
                break
        if len(picked) < 3:                   # لو المواضيع خلصت، كمّل من غير شرط التنويع
            for score, it in scored:
                if len(picked) >= 3:
                    break
                if any(it is p for p in picked):
                    continue
                picked.append(it)
        manual = (curated or {}).get("top3_" + tab) or []
        if manual:
            byu = {i.get("url"): i for i in pool}
            manual_items = [byu[u] for u in manual if u in byu]
            seen = set(i.get("url") for i in manual_items)
            for it in picked:
                if len(manual_items) >= 3:
                    break
                if it.get("url") not in seen:
                    manual_items.append(it)
            picked = manual_items[:3]
        out[tab] = [i.get("url") for i in picked]
    return out




# (٣١/١٢) RSS اليوم السابع بقى صفحة HTML (مفيش <item>)، فالعاجل المصري بقى من صدى البلد وفيتو
BREAKING_FEEDS = [("https://www.elbalad.news/rss.aspx?cat=1", "صدى البلد"),
                  ("https://www.vetogate.com/rss", "فيتو")]


def source_breaking_titles():
    """عناوين قسم «أخبار عاجلة» عند المصادر اللي بتوفره كـRSS — المصدر هو اللي بيحدد العاجل."""
    out = {}
    for url, src in BREAKING_FEEDS:
        try:
            xml = get(url)
        except Exception as e:
            print("breaking feed fail", src, e, file=sys.stderr)
            continue
        n = 0
        for it in re.findall(r"<item>(.*?)</item>", xml, re.S):
            m = re.search(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", it, re.S)
            if not m:
                continue
            t = re.sub(r"\s+", " ", m.group(1)).strip()
            k = re.sub(r"[^\u0600-\u06FFA-Za-z0-9]", "", t)[:40]
            if k:
                out[k] = src
                n += 1
        print("breaking feed", src, n, file=sys.stderr)
    return out

def apply_manual_breaking(items):
    """قايمة العاجل المكتوبة يدويًا في breaking.json — بتغلب الكلمات المفتاحية."""
    path = os.path.join(HERE, "breaking.json")
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception:
        return []
    entries = d.get("items") if isinstance(d, dict) else d
    if not entries:
        return []
    byu = {i.get("url"): i for i in items}
    out = []
    for e in entries:
        it = byu.get(e.get("url"))
        if not it:
            continue
        tab = e.get("tab") or it.get("tab")
        it["tab"] = tab            # الخبر يتبع القسم اللي كاتبه في القايمة
        it["breaking"] = True
        out.append({"url": it["url"], "tab": tab, "rank": e.get("rank", 99),
                    "why": e.get("why", ""), "title": it["title"],
                    "source": it["source"], "published": it["published"]})
    out.sort(key=lambda x: (x["tab"], x["rank"]))
    return out


def _tab_of(it):
    t = it.get("tab") or "world"
    return t


def _explained(it):
    return bool(it.get("khulasa") and it.get("dalala"))


def _score_of(it, dt, half_life_days):
    """درجة أهمية الخبر: وزن المصدر + عاجل + الحداثة (بس الحداثة مش بتاخد كل حاجة)."""
    age_h = max(0.0, (NOW - dt).total_seconds() / 3600.0)
    age_term = max(0.0, half_life_days * 24.0 - age_h) / max(1.0, half_life_days * 4.0)
    score = MAJOR.get(it.get("source"), 1) * 3.0 + age_term
    if it.get("breaking"):
        score += 4.0
    return score


def update_week_pool(items):
    """مخزون أسبوعي خاص بملخص الأسبوع: بيحتفظ بأخبار آخر ٨ أيام اللي ليها شرح (مش بينشر)."""
    path = os.path.join(HERE, "week_pool.json")
    old = []
    try:
        if os.path.exists(path):
            d = json.load(open(path, encoding="utf-8"))
            old = d.get("items", []) if isinstance(d, dict) else d
    except Exception as e:
        print("week pool read fail", e, file=sys.stderr)
    seen = {}
    for it in (items or []) + old:
        if not _explained(it):
            continue
        k = url_key(it.get("url"))
        if not k:
            continue
        prev = seen.get(k)
        if prev is None or (len(str(it.get("khulasa") or "")) > len(str(prev.get("khulasa") or ""))):
            seen[k] = it
    merged = list(seen.values())
    cutoff = (NOW - datetime.timedelta(days=WEEK_POOL_DAYS)).isoformat()
    merged = [i for i in merged if (i.get("published") or "") >= cutoff]
    merged.sort(key=lambda i: i.get("published", ""), reverse=True)
    merged = merged[:WEEK_POOL_MAX]
    try:
        json.dump({"updated_at": NOW.isoformat(), "count": len(merged), "items": merged},
                  open(path, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception as e:
        print("week pool write fail", e, file=sys.stderr)
    return len(merged)


def update_highlights():
    """ملخص الأسبوع لكل تاب على حدة: أهم خبر في كل يوم من أيام الأسبوع السبعة، مش يوم واحد بس."""
    ap = os.path.join(HERE, "week_pool.json")
    if not os.path.exists(ap):
        ap = os.path.join(HERE, "archive.json")
    items = []
    try:
        d = json.load(open(ap, encoding="utf-8"))
        items = d.get("items", []) if isinstance(d, dict) else d
    except Exception as e:
        print("highlights read fail", e, file=sys.stderr)
    cutoff = (NOW - datetime.timedelta(days=HIGHLIGHT_DAYS)).date()
    by_tab_day = {}
    for it in items:
        if not _explained(it):
            continue
        try:
            dt = datetime.datetime.fromisoformat(it.get("published"))
        except Exception:
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=CAIRO)
        dt = dt.astimezone(CAIRO)
        # (٣١/١٢ — طلب إيهاب) أهم الأسبوع مبيشملش النهاردة: النهاردة مكانه «أهم الأخبار» بس
        if dt.date() < cutoff or dt.date() >= NOW.date():
            continue
        by_tab_day.setdefault((_tab_of(it), dt.date()), []).append((_score_of(it, dt, 7), dt, it))

    out = []
    by_tab = {}
    for (tab, day) in by_tab_day:
        by_tab_day[(tab, day)].sort(key=lambda t: (-t[0], -t[1].timestamp()))

    tabs = sorted({t for (t, _d) in by_tab_day})
    for tab in tabs:
        picked, per_src, seen_url = [], {}, set()
        days = sorted({d for (t, d) in by_tab_day if t == tab}, reverse=True)

        def take(cands, limit, day):
            n = 0
            for score, dt, it in cands:
                if n >= limit or len(picked) >= 12:
                    break
                src = it.get("source") or "مصادر أخرى"
                k = url_key(it.get("url"))
                if not k or k in seen_url:
                    continue
                if per_src.get(src, 0) >= 2:
                    continue
                seen_url.add(k); per_src[src] = per_src.get(src, 0) + 1
                picked.append((score, dt, it, day))
                n += 1

        # يوم ورا يوم: أهم خبر في كل يوم من أيام الأسبوع (الأساس)
        for d in days:
            take(by_tab_day[(tab, d)], 1, d)
        # وبعدين نملّي باقي المساحة بثاني وثالث أهم خبر في الأيام، من غير ما نسيطر على يوم واحد
        for d in days:
            take(by_tab_day[(tab, d)][1:], 2, d)
        picked.sort(key=lambda t: -t[1].timestamp())
        lst = []
        for score, dt, it, d in picked:
            lst.append({"title": it.get("title"), "dalala": it.get("dalala"), "khulasa": it.get("khulasa"),
                        "source": it.get("source") or "مصادر أخرى", "url": it.get("url"),
                        "published": it.get("published"), "tab": tab, "day": d.isoformat(),
                        "image": it.get("image"), "breaking": bool(it.get("breaking"))})
        by_tab[tab] = lst
        out.extend(lst)

    out.sort(key=lambda i: (i["published"] or ""), reverse=True)
    try:
        for t in list(by_tab):
            by_tab[t], _d = clean_data.clean_list(by_tab[t])
        out, _dropped = clean_data.clean_list(out)
        json.dump({"updated_at": NOW.isoformat(), "count": len(out), "days": HIGHLIGHT_DAYS,
                   "items": out, "by_tab": by_tab},
                  open(os.path.join(HERE, "highlights.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    except Exception as e:
        print("highlights write fail", e, file=sys.stderr)
    return len(out)



def build_digest():
    """ملخص أمس لكل تاب على حدة: أهم أخبار التاب نفسه من يوم أمس (أو أقرب يوم قبله لو مفيش)."""
    ap = os.path.join(HERE, "week_pool.json")
    if not os.path.exists(ap):
        ap = os.path.join(HERE, "archive.json")
    items = []
    try:
        d = json.load(open(ap, encoding="utf-8"))
        items = d.get("items", []) if isinstance(d, dict) else d
    except Exception as e:
        print("digest read fail", e, file=sys.stderr)
    yday = (NOW - datetime.timedelta(days=1)).date()
    AR_MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
    TABS_ALL = ["egypt", "world", "sport", "markets", "stocks", "global", "weather"]
    buckets = {}
    for it in items:
        if not _explained(it):
            continue
        try:
            dt = datetime.datetime.fromisoformat(it.get("published"))
        except Exception:
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=CAIRO)
        dt = dt.astimezone(CAIRO)
        d = dt.date()
        if d > yday:
            continue
        buckets.setdefault((_tab_of(it), d), []).append((_score_of(it, dt, 2), dt, it))
    for k in buckets:
        buckets[k].sort(key=lambda t: (-t[0], -t[1].timestamp()))

    out = []
    by_tab = {}
    for tab in TABS_ALL:
        days = sorted({d for (t, d) in buckets if t == tab}, reverse=True)
        if not days:
            continue
        day = days[0]                       # أمس، وإلا أقرب يوم قبله للتاب ده بس
        picked, per_src, seen_url = [], {}, set()
        for score, dt, it in buckets[(tab, day)]:
            k = url_key(it.get("url"))
            if not k or k in seen_url:
                continue
            src = it.get("source") or "مصادر أخرى"
            if per_src.get(src, 0) >= 4:
                continue
            seen_url.add(k); per_src[src] = per_src.get(src, 0) + 1
            rec = {"title": it.get("title"), "khulasa": it.get("khulasa"), "dalala": it.get("dalala"),
                   "summary": it.get("summary"), "source": src, "url": it.get("url"),
                   "published": it.get("published"), "tab": tab, "image": it.get("image"),
                   "day": day.isoformat()}
            if day != yday:
                rec["label"] = "ملخص " + str(day.day) + " " + AR_MONTHS[day.month - 1]
            picked.append(rec)
            if len(picked) >= 10:
                break
        if not picked:
            continue
        by_tab[tab] = picked
        out.extend(picked)

    payload = {"generated_at": NOW.isoformat(), "date": yday.isoformat(), "count": len(out),
               "items": out, "by_tab": by_tab}
    try:
        if isinstance(payload.get("items"), list):
            payload["items"], _d = clean_data.clean_list(payload["items"])
        for t in list(payload.get("by_tab") or {}):
            payload["by_tab"][t], _d2 = clean_data.clean_list(payload["by_tab"][t])
        json.dump(payload, open(os.path.join(HERE, "digest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception as e:
        print("digest write fail", e, file=sys.stderr)
    return len(out)


# ---- تصنيف موضوعي: كل تاب أخبار محصور في موضوعه ----
WEATHER_KW = ["طقس", "أمطار", "مطر", "حرارة", "موجة حار", "موجة برد", "سيول", "عاصفة", "رياح",
              "ثلوج", "شبورة", "رطوبة", "أرصاد", "الأحوال الجوية", "برد", "درجات الحرارة"]
GLOBAL_KW = ["وول ستريت", "ناسداك", "داو جونز", "ستاندرد آند بورز", "s&p", "فوتسي", "داكس", "كاك 40",
             "نيكاي", "هانج سونج", "شنغهاي", "البورصة العالمية", "البورصات العالمية", "الأسواق العالمية",
             "الفيدرالي", "الاحتياطي الفيدرالي", "بورصة نيويورك", "الأسهم الأمريكية", "الأسهم الأوروبية",
             "الأسهم الآسيوية", "أسواق المال العالمية", "مؤشرات الأسواق العالمية"]
EGYPT_KW = ["مصر", "الجنيه المصري", "البورصة المصرية", "egx", "عيار", "مصرواي", "القاهرة", "المصري",
            "الحكومة المصرية", "البنك المركزي المصري", "جنيهًا", "جنيه مصري"]
STOCKS_EG_KW = ["البورصة المصرية", "egx", "مؤشر", "الشركات المقيدة", "نتائج أعمال", "توزيعات",
                "أسهم مصرية", "السوق المصري", "جلسة البورصة", "رأس المال السوقي", "المساهمين", "الطرح"]


STRONG_GLOBAL = ["وول ستريت", "ناسداك", "داو جونز", "ستاندرد آند بورز", "s&p", "فوتسي", "داكس",
                 "كاك 40", "نيكاي", "هانج سونج", "شنغهاي", "الفيدرالي", "الاحتياطي الفيدرالي",
                 "بورصة نيويورك", "بورصة لندن", "بورصة طوكيو"]
LOCAL_PRICE = ["في مصر", "عيار", "جنيهًا", "جنيه مصري", "الجنيه المصري", "مصرواي",
               "البورصة المصرية", "سعر الذهب في", "أسعار الذهب فى", "سعر الذهب اليوم",
               "سعر جرام", "سعر الدولار في", "أسعار العملات في مصر"]


def _has(text, kws):
    t = (text or "").lower()
    return any(k.lower() in t for k in kws)


def tab_ok(c, tab):
    """يرجّع True لو الخبر يخص موضوع التاب فعلًا."""
    text = (c.get("title") or "") + " " + (c.get("summary") or "")
    if tab == "weather":
        return _has(text, WEATHER_KW)
    if tab == "global":
        # مضمون عالمي صريح = يظهر، حتى لو بيذكر مصر (قرار الفيدرالي أو البترول بيأثر هنا وهناك)
        if _has(text, STRONG_GLOBAL):
            return True
        # عبارة عامة زي «البورصة العالمية» مسموحة بس لو مش خبر أسعار محلية
        return _has(text, GLOBAL_KW) and not _has(text, LOCAL_PRICE)
    if tab == "sport":
        return True
    if tab == "stocks":
        if _has(text, STOCKS_EG_KW):
            return True
        # خبر عالمي بيأثر على مصر بيظهر في التابين
        return _has(text, GLOBAL_KW) and _has(text, EGYPT_KW)
    return True


# (٣١/١٢ — طلب الأب) مصادر ملهاش RSS شغال: بنقرا صفحة القائمة نفسها ونستخرج العنوان والرابط.
HTML_FEEDS = [
    ("https://www.shorouknews.com/", "الشروق", "egypt",
     r'<a[^>]+href="(/news/view\.aspx\?[^"]+)"[^>]*>(.{25,160}?)</a>'),
    ("https://www.youm7.com/Section/2/1/", "اليوم السابع", "egypt", "jsonld"),
    ("https://www.aljazeera.net/egypt/", "الجزيرة مصر", "egypt", "jsonld"),
    ("https://www.cairo24.com/", "القاهرة 24", "egypt", "jsonld"),
]


def scrape_jsonld(url, src, tab):
    """(٣١/١٢) صفحات القوائم بتحط JSON-LD فيه itemListElement بـ url و name — أنضف من HTML.
    بنستخرج العنوان والرابط والتاريخ (من اللينك نفسه) ونرمي أي خبر أقدم من السقف."""
    out = []
    try:
        h = get(url, timeout=14)
    except Exception as e:
        print("jsonld fail", src, str(e)[:40], file=sys.stderr)
        return out
    seen = set()
    for m in re.finditer(r'"url"\s*:\s*"([^"]+)"\s*,\s*"name"\s*:\s*"((?:[^"\\]|\\.)*)"', h):
        u, raw = m.group(1), m.group(2)
        try:
            t = json.loads('"' + raw + '"')
        except Exception:
            t = raw
        t = clean(t)
        if not u or len(t) < 25 or u in seen:
            continue
        if len(re.findall(r"[\u0600-\u06FF]", t)) < 12:
            continue
        _pub = NOW
        _dm = re.search(r"/(20\d{2})/(\d{1,2})/(\d{1,2})/", u)
        if _dm:
            try:
                _pub = datetime.datetime(int(_dm.group(1)), int(_dm.group(2)), int(_dm.group(3)),
                                         12, 0, tzinfo=CAIRO)
            except Exception:
                _pub = NOW
        if (NOW - _pub).total_seconds() / 3600.0 > MAX_AGE_HOURS:
            continue
        seen.add(u)
        out.append({"title": t, "url": u if u.startswith("http") else urllib.parse.urljoin(url, u),
                    "pub": _pub, "desc": "", "src": src, "tab": tab, "off": 0, "google": False,
                    "eg_src": True})
        if len(out) >= 20:
            break
    return out


def scrape_list(url, src, tab, pat):
    out = []
    try:
        h = get(url, timeout=12)
    except Exception as e:
        print("scrape fail", src, str(e)[:40], file=sys.stderr)
        return out
    seen = set()
    for m in re.finditer(pat, h, re.S):
        u = m.group(1)
        t = clean(re.sub(r"<[^>]+>", " ", m.group(2)))
        if not u or not t or len(t) < 25 or u in seen:
            continue
        if len(re.findall(r"[\u0600-\u06FF]", t)) < 10:
            continue
        seen.add(u)
        # (٣١/١٢) التاريخ من اللينك نفسه (cdate=DDMMYYYY) — ممنوع خبر قديم يظهر كأنه جديد
        _pub = NOW
        _dm = re.search(r"cdate=(\d{2})(\d{2})(\d{4})", u)
        if _dm:
            try:
                _pub = datetime.datetime(int(_dm.group(3)), int(_dm.group(2)), int(_dm.group(1)),
                                         12, 0, tzinfo=CAIRO)
            except Exception:
                _pub = NOW
        if (NOW - _pub).total_seconds() / 3600.0 > MAX_AGE_HOURS:
            continue
        out.append({"title": t, "url": urllib.parse.urljoin(url, u), "pub": _pub, "desc": "",
                    "src": src, "tab": tab, "off": 0, "google": False, "eg_src": True})
    return out[:12]


EN_FEEDS = [
    ("https://feeds.bbci.co.uk/news/world/rss.xml", "BBC News"),
    ("https://feeds.bbci.co.uk/news/business/rss.xml", "BBC News"),
    ("https://www.egyptindependent.com/feed/", "Egypt Independent"),
    ("https://www.dailynewsegypt.com/feed/", "Daily News Egypt"),
    ("https://enterprise.press/feed/", "Enterprise"),
]
EN_GNEWS = [
    ("site:reuters.com world", "Reuters"),
    ("site:apnews.com", "AP"),
    ("site:english.ahram.org.eg", "Ahram Online"),
]
EN_SPORT = re.compile(r'\b(football|match|league|goal|club|coach|stadium|cup|derby|Salah)\b', re.I)
EN_STOCKS = re.compile(r'\b(EGX|bourse|stock exchange|index|shares)\b', re.I)
EN_MONEY = re.compile(r'\b(oil|gold|dollar|pound|currency|price|prices|inflation|interest rate|brent)\b', re.I)
EN_EGYPT = re.compile(r'\b(Egypt|Egyptian|Cairo|Sisi|Giza|Alexandria|Sinai|Nile|parliament|ministry)\b', re.I)
EN_WEATHER = re.compile(r'\b(weather|temperature|heatwave|rain|forecast)\b', re.I)


def en_tab(title, desc):
    t = (title or '') + ' ' + (desc or '')
    if EN_WEATHER.search(t) and not EN_SPORT.search(t):
        return 'weather'
    if EN_SPORT.search(t):
        return 'sport'
    if EN_STOCKS.search(t):
        return 'stocks'
    if EN_MONEY.search(t):
        return 'markets'
    if EN_EGYPT.search(t):
        return 'egypt'
    return 'world'


def build_english():
    """أخبار إنجليزية منشورة أصلًا بالإنجليزي — مفيش ترجمة آلية."""
    out = []
    seen = set()
    for u, src in EN_FEEDS:
        try:
            for it in parse_rss(get(u, timeout=12))[:14]:
                it['src'] = it.get('src') or src
                out.append(it)
        except Exception as e:
            print('en feed fail', src, e, file=sys.stderr)
    for q, src in EN_GNEWS:
        try:
            u = 'https://news.google.com/rss/search?q=%s&hl=en-US&gl=US&ceid=US:en' % urllib.parse.quote(q)
            for it in parse_rss(get(u, timeout=12))[:14]:
                it['src'] = src
                out.append(it)
        except Exception as e:
            print('en gnews fail', src, e, file=sys.stderr)
    out.sort(key=lambda x: x['pub'].timestamp() if x.get('pub') else 0, reverse=True)
    items, per = [], {}
    for c in out:
        if not c.get('pub') or not c.get('title') or not c.get('url'):
            continue
        if bad_url(c.get('url')):
            continue
        key = re.sub(r'[^A-Za-z0-9]', '', c['title'])[:50].lower()
        if key in seen:
            continue
        seen.add(key)
        tab = en_tab(c['title'], c.get('desc'))
        if per.get(tab, 0) >= 8:
            continue
        per[tab] = per.get(tab, 0) + 1
        items.append({
            'title': c['title'], 'url': c['url'], 'summary': c.get('desc') or '',
            'source': c.get('src') or '', 'tab': tab, 'lang': 'en',
            'published': c['pub'].astimezone().isoformat(),
            'pending_explain': False, 'breaking': False, 'image': None,
        })
    print('english items', len(items), {t: n for t, n in per.items()}, file=sys.stderr)
    return items


# ─── قاعدة الشرح (قرار ٢٧/١٢ ٨:١٨م): الكارت لازم شرح حقيقي ───
# مفيش شرح حقيقي → البند يتأجل (مش يختفي) لحد ٣ ساعات من نشره، وبعدها ينشر بالاحتياطي.
# استثناء: أرقام السوق/البورصة والبنك المركزي — الكارت بتاعهم هو الرقم نفسه → احتياطي فورًا.
# كل بند اتحوّل للاحتياطي أو اتأجل بيتكتب في explain_log بالسبب.
EXPLAIN_GRACE_H = 3.0
EXPLAIN_FLOOR = 62
FALLBACK_PREFIX = "التفاصيل في المصدر"



def ensure_explains(payload):
    """(٣١/١٢) ممنوع ننشر بند من غير «نفهم إيه» أو بجملة مقطوعة من أولها."""
    fixed = 0
    for it in (payload.get("items") or []):
        kh = (it.get("khulasa") or "").strip()
        frag = bool(re.match(r'^[\)\]\»"\.,،؛]', kh)) or bool(
            re.match(r'^\d+(?:[.,]\d+)?\s*(?:في|من|على|درجات|كم|كيلو|متر|%|شخص|قتيل|مصاب|عام|سنة|جنيه|دولار)', kh))
        if kh and not frag:
            continue
        # (٣١/١٢ — طلب الأب) ممنوع نكرر ملخص الخبر: لو مفيش مصطلح يستحق شرح، الطبقة تتشال
        try:
            import terms as _tm
            it["khulasa"] = _tm.explain(it.get("title"), it.get("summary"), it.get("details")) or ""
        except Exception:
            it["khulasa"] = ""
        fixed += 1
    return fixed

_KH_JUNK = ("بقلم", "وقت القراءة", "شارِكْ", "اقرأ آخر مقالات", "حفظ ", "طباعة", "نسخ الرابط")


def _kh_junk(kh):
    """(٣١/١٢ — طلب الأب) شرح مش حقيقي: جملة مقطوعة من نص صفحة، سطر كاتب، أو رابط."""
    k = (kh or "").strip()
    if not k:
        return True
    if k.startswith(FALLBACK_PREFIX):
        return True
    if any(j in k for j in _KH_JUNK):
        return True
    if k[0] in "ؤئءةى":
        return True          # بداية مقطوعة من نص الصفحة
    # (٣١/١٢) جملة بادئة بحرف ربط = مقطوعة من نص الصفحة مش شرح
    _first = re.split(r'\s+', k)[0]
    if _first in ("بنحو", "بحلول", "بحضور", "وفق", "مقارنة", "وسط", "بعد", "قبل", "خلال",
                  "حسب", "نتيجة", "بسبب", "رغم", "مع", "في", "من", "على", "أن", "إن", "كما"):
        return True
    if len(k) < 25:
        return True
    return False


def explain_fallback(src):
    return "%s — %s." % (FALLBACK_PREFIX, src or "المصدر")


def _is_real_explain(kh):
    kh = (kh or "").strip()
    return bool(kh) and not kh.startswith(FALLBACK_PREFIX)


def _numbers_card(it):
    """أرقام السوق/البورصة/البنك المركزي: الكارت نفسه رقم — ميتأجلش."""
    tab = it.get("tab") or ""
    hay = (it.get("title") or "") + " " + (it.get("summary") or "")
    if "البنك المركزي" in hay:
        return True
    if not re.search(r"\d", hay):
        return False          # مفيش رقم في الكارت — مش كارت أرقام
    if tab in ("markets", "stocks"):
        return True
    # أرقام السوق اللي بتقع في تاب مصر (الذهب/الدولار/المؤشر) — الكارت برضه هو الرقم
    return any(w in hay for w in ("الذهب", "عيار", "الجرام", "الدولار", "اليورو", "المؤشر",
                                  "EGX", "البورصة", "الأسهم", "السهم", "البرميل", "سعر الصرف",
                                  "الفائدة", "التضخم"))


def _tied_to_title(kh, title):
    """الشرح لازم يكون عن نفس الخبر: أول جملة فيه لازم تشترك في كلمة دالة مع العنوان.
    (اتكشف ٢٧/١٢: استخراج نص بعض الصفحات بيرجّع قوايم «الأكثر قراءة» أو تعليق صورة،
    فالشرح يطلع عن خبر تاني — ده أسوأ من مفيش شرح.)"""
    first = re.split(r"(?<=[.!؟])\s+", (kh or "").strip())[0]
    return bool(_words(title) & _words(first))


def _age_hours(ts, now):
    try:
        t = datetime.datetime.fromisoformat(str(ts))
        if t.tzinfo is None:
            t = t.replace(tzinfo=CAIRO)
        return (now - t.astimezone(CAIRO)).total_seconds() / 3600.0
    except Exception:
        return 999.0


_NUMBERS_CACHE = {}


def _numbers_dalala(it):
    """دلالة كارت أرقام: من الرقم المنشور في تاب «أرقام» نفسه، مش جملة عامة."""
    try:
        if not _NUMBERS_CACHE:
            _d = json.load(open(os.path.join(HERE, "numbers.json"), encoding="utf-8"))
            _NUMBERS_CACHE["items"] = _d.get("items") or []
        cand = _NUMBERS_CACHE["items"]
    except Exception:
        return None
    hay = (it.get("title") or "") + " " + (it.get("summary") or "")
    best = None
    FIN_OK = ("دولار", "ذهب", "يورو", "جنيه", "إسترليني", "ريال", "درهم", "دينار",
              "مؤشر", "EGX", "برميل", "أونصة", "سعر", "فايدة", "تضخم")
    for c in cand:
        lab = (c.get("label") or "").strip()
        if not lab or lab not in hay:
            continue
        if not any(k in lab for k in FIN_OK):
            continue
        if best is None or len(lab) > len(best.get("label") or ""):
            best = c
    if not best:
        return None
    val = (best.get("sell") or best.get("buy") or best.get("value") or "").strip()
    if not val:
        return None
    at = (best.get("at") or "").strip()
    return "%s عند %s (تحديث %s) — الرقم المنشور في تاب أرقام." % (best.get("label"), val, at or "—")


ENTITY_TERMS = ("الدعم السريع", "البنك المركزي", "بورصة مصر", "البورصة المصرية", "مؤشر EGX",
                "سعر الدولار", "الفيدرالي الأمريكي", "وول ستريت", "أوبك", "حماس", "حزب الله",
                "الاتحاد الأوروبي", "الأمم المتحدة", "مجلس الأمن", "البنك الدولي", "صندوق النقد",
                "الدوري المصري", "دوري أبطال أوروبا", "الأهلي", "الزمالك", "بيراميدز",
                "قناة السويس", "الجنيه المصري", "الذهب عيار", "الغاز الطبيعي", "الناتو", "أوبك+",
                "النفط", "الذهب", "الدولار", "البورصة", "المؤشر", "اليورو", "القمح",
                "الكهرباء", "الغاز", "الأسهم", "السهم", "الإيجار", "الرسوم")


def title_df(items):
    """تكرار كل كلمة في عناوين الإصدار — الكلمة النادرة (١-٢ عنوان) بتعتبر كيان."""
    df = {}
    for it in items:
        for w in set(_norm(x) for x in re.findall(r"[\u0600-\u06FF]{3,}", it.get("title") or "")):
            if w and w not in AR_STOP:
                df[w] = df.get(w, 0) + 1
    return df


def entities_of(t, df):
    """كيانات: أرقام، مصطلحات مركّبة، وكلمات نادرة في الإصدار (أسماء أعلام).
    الكلمة الشائعة (بتتكرر في عناوين كتير) مش كيان — عشان «العراق» ما تعديش دلالة خبر سوداني."""
    out = set()
    t = t or ""
    for m in re.finditer(r"\d+(?:[.,]\d+)?", t):
        out.add("n:" + m.group())
    for term in ENTITY_TERMS:
        if term in t:
            out.add("e:" + term)
    for w in re.findall(r"[\u0600-\u06FF]{4,}", t):
        nw = _norm(w)
        if not nw or nw in AR_STOP:
            continue
        if df.get(nw, 0) <= 2:
            out.add("w:" + nw)
    return out


def _dalala_tied(dl, it, df):
    if not (dl or "").strip():
        return False
    return bool(entities_of(dl, df) & entities_of(it.get("title") or "", df))


BOILER_PREFIX = ("يقدم", "نقدم", "تقدم", "موقع", "بوابة", "يغطي", "يعرض", "نعرض", "يوفر", "متابعة أخبار")


def _is_boilerplate(kh, it):
    """شرح بلربويت: وصف موقع/قسم، أو العنوان + اسم المصدر بس — مش شرح."""
    k = (kh or "").strip()
    if not k:
        return True
    if k.startswith(BOILER_PREFIX):
        return True
    tw = _words(it.get("title"))
    sw = _words(it.get("source"))
    extra = _words(k) - tw - sw
    return len(extra) < 3


def apply_explain_gate(items):
    """شرح حقيقي، أو تأجيل لحد ٣ ساعات، أو احتياطي. بيرجّع (items, deferred, stats, log)."""
    try:
        import explain_auto as ea
    except Exception as _e:
        print("explain_auto skip", _e, file=sys.stderr)
        ea = None

    class _EaStub(object):
        """احتياطي لو explain_auto وقع: الدلالة من تاب البند، والشرح يفضل مطلوب."""
        DALALA = {"egypt": "خبر مصري؛ المتابعة هنا لمتابعة أثره على الأسعار والخدمات في مصر.",
                  "world": "خبر خارجي؛ تأثيره بيوصل لمصر عبر الأسعار والطاقة والاستيراد.",
                  "markets": "خبر أسواق؛ الأسعار في التاب بتتحدث لوحدها مع كل قراءة.",
                  "stocks": "خبر بورصة مصرية؛ الأرقام في كروت المؤشرات فوق محدثة.",
                  "global": "خبر بورصة عالمية؛ بيأثر على شهية المخاطرة والأسواق الناشئة.",
                  "sport": "خبر رياضي؛ مالوش أثر اقتصادي.",
                  "weather": "خبر طقس؛ بيفرق في التنقل والزراعة والكهرباء.",
                  "info": "معلومة عامة؛ مصدرها مكتوب جنبها.",
                  "books": "دليل قراءة؛ مالوش أثر اقتصادي."}

        @staticmethod
        def build_khulasa(it):
            return None

    if ea is None:
        ea = _EaStub
    prev_map = {}
    try:
        _p = json.load(open(os.path.join(HERE, "news.json"), encoding="utf-8"))
        for _d in (_p.get("deferred") or []):
            _k = url_key(_d.get("url"))
            if _k:
                prev_map[_k] = _d
    except Exception:
        prev_map = {}
    now = datetime.datetime.now(CAIRO)
    _df = title_df(items)
    filled = 0
    dal_filled = 0
    stats_pre_reject = []
    _TEMPLATES = set((getattr(ea, "DALALA", {}) or {}).values())
    for it in items:
        if _is_real_explain(it.get("khulasa")) and not _is_boilerplate(it.get("khulasa"), it):
            it["pending_explain"] = False
            continue
        k = None
        if ea is not None:
            try:
                k = ea.build_khulasa(it)
            except Exception:
                k = None
        if k and _is_real_explain(k) and _tied_to_title(k, it.get("title")) and not _is_boilerplate(k, it):
            it["khulasa"] = k
            it["pending_explain"] = False
            filled += 1
        else:
            it["khulasa"] = ""
            it["pending_explain"] = True
        cur_dl = (it.get("dalala") or "").strip()
        if (not cur_dl) or cur_dl in _TEMPLATES or not _dalala_tied(cur_dl, it, _df):
            if cur_dl and cur_dl not in _TEMPLATES:
                stats_pre_reject.append({"url": it.get("url"), "title": (it.get("title") or "")[:80],
                                         "reason": "dalala_untied", "dalala": cur_dl[:120]})
            d = None
            if ea is not None:
                try:
                    d = ea.build_dalala(it)
                except Exception:
                    d = None
            if d and _dalala_tied(d, it, _df):
                it["dalala"] = d
                dal_filled += 1
            else:
                it["dalala"] = ""
    keep, deferred, log = [], [], []
    stats = {"real": 0, "filled": filled, "dal_filled": dal_filled, "numbers": 0, "timeout": 0,
             "deferred": 0, "reinject": 0, "floor": 0, "dalala_template": 0,
             "dalala_rejected": 0, "dalala_untied": 0, "dalala_fixed": 0,
             "kh_boilerplate": 0, "kh_dup_title": 0}
    for it in items:
        kh_ok = _is_real_explain(it.get("khulasa"))
        dl_ok = bool((it.get("dalala") or "").strip())
        if kh_ok:
            stats["real"] += 1
            if not dl_ok:      # الشرح مش شرط للدلالة — بس لازم سطر دلالة يطلع
                it["dalala"] = _numbers_dalala(it) or (ea.DALALA.get(it.get("tab")) or ea.DALALA["world"])
                stats["dalala_template"] += 1
            keep.append(it)
            continue
        k = url_key(it.get("url"))
        first = (prev_map.get(k) or {}).get("defer_since")
        age_pub = _age_hours(it.get("published"), now)
        age_def = _age_hours(first, now) if first else age_pub
        rec = {"url": it.get("url"), "title": (it.get("title") or "")[:90],
               "age_h": round(age_def, 2), "breaking": bool(it.get("breaking"))}
        if _numbers_card(it):
            if not kh_ok:
                it["khulasa"] = explain_fallback(it.get("source"))
                stats["numbers"] += 1
            if not dl_ok:
                it["dalala"] = _numbers_dalala(it) or (ea.DALALA.get(it.get("tab")) or ea.DALALA["world"])
                stats["dalala_template"] += 1
                rec["dalala_reason"] = "numbers"
            it["pending_explain"] = False
            rec["reason"] = "numbers"
            keep.append(it)
        elif age_def >= EXPLAIN_GRACE_H:
            if not kh_ok:
                it["khulasa"] = explain_fallback(it.get("source"))
                stats["timeout"] += 1
            if not dl_ok:
                it["dalala"] = _numbers_dalala(it) or (ea.DALALA.get(it.get("tab")) or ea.DALALA["world"])
                stats["dalala_template"] += 1
                rec["dalala_reason"] = "dalala_template"
            it["pending_explain"] = False
            rec["reason"] = "timeout_3h"
            keep.append(it)
        else:
            d = dict(it)
            d["defer_since"] = first or it.get("published") or now.isoformat()
            deferred.append(d)
            rec["reason"] = "deferred" + (":breaking" if it.get("breaking") else "")
            stats["deferred"] += 1
        log.append(rec)
    kept_keys = {url_key(i.get("url")) for i in keep}
    def_keys = {url_key(d.get("url")) for d in deferred}
    for k, d in prev_map.items():
        if k in kept_keys or k in def_keys:
            continue
        it = {kk: vv for kk, vv in d.items() if kk != "defer_since"}
        first = d.get("defer_since")
        age_def = _age_hours(first, now) if first else _age_hours(it.get("published"), now)
        if age_def >= EXPLAIN_GRACE_H:
            it["khulasa"] = explain_fallback(it.get("source"))
            if not (it.get("dalala") or "").strip():
                it["dalala"] = _numbers_dalala(it) or (ea.DALALA.get(it.get("tab")) or ea.DALALA["world"])
                stats["dalala_template"] += 1
            it["pending_explain"] = False
            keep.append(it)
            kept_keys.add(k)
            stats["reinject"] += 1
            log.append({"url": it.get("url"), "title": (it.get("title") or "")[:90],
                        "age_h": round(age_def, 2), "reason": "timeout_3h_reinject"})
        else:
            deferred.append(d)
    if len(keep) < EXPLAIN_FLOOR and deferred:
        deferred.sort(key=lambda x: _age_hours(x.get("published"), now))
        while deferred and len(keep) < EXPLAIN_FLOOR:
            d = deferred.pop(0)
            it = {kk: vv for kk, vv in d.items() if kk != "defer_since"}
            it["khulasa"] = explain_fallback(it.get("source"))
            if not (it.get("dalala") or "").strip():
                it["dalala"] = _numbers_dalala(it) or (ea.DALALA.get(it.get("tab")) or ea.DALALA["world"])
                stats["dalala_template"] += 1
            it["pending_explain"] = False
            keep.append(it)
            stats["floor"] += 1
            log.append({"url": it.get("url"), "title": (it.get("title") or "")[:90],
                        "age_h": round(_age_hours(it.get("published"), now), 2), "reason": "floor"})
    keep.sort(key=lambda i: i.get("published") or "", reverse=True)
    # بوابة: ممنوع يطلع بند بدلالة حقيقية مش متصلة بعنوانه بكيان
    _tmpl_vals = set((getattr(ea, "DALALA", {}) or {}).values())
    for _it in keep:
        _dl = (_it.get("dalala") or "").strip()
        if _dl and _dl not in _tmpl_vals and not _dl.endswith("تاب أرقام.") and not _dalala_tied(_dl, _it, _df):
            _it["dalala"] = _numbers_dalala(_it) or (ea.DALALA.get(_it.get("tab")) or ea.DALALA["world"])
            stats["dalala_fixed"] += 1
            log.append({"url": _it.get("url"), "title": (_it.get("title") or "")[:90],
                        "reason": "dalala_untied_fixed"})
    # (٣١/١٢ — طلب الأب) «الدلالة ليك» ممنوع تكرر رقم من التفاصيل
    _num_re = re.compile(r'\d[\d,\.]*')
    for _it in keep:
        _dl = (_it.get("dalala") or "").strip()
        if not _dl:
            continue
        _dn = set(_num_re.findall(_it.get("details") or ""))
        if _dn and (set(_num_re.findall(_dl)) & _dn):
            _it["dalala"] = (ea.DALALA.get(_it.get("tab")) or ea.DALALA["world"])
            stats["dalala_num_dup"] = stats.get("dalala_num_dup", 0) + 1
    stats["dalala_untied"] = sum(1 for _it in keep
        if (_it.get("dalala") or "").strip()
        and (_it.get("dalala") or "").strip() not in _tmpl_vals
        and not (_it.get("dalala") or "").endswith("تاب أرقام.")
        and not _dalala_tied(_it.get("dalala") or "", _it, _df))
    # بوابة الشرح: ممنوع بلربويت أو عنوان مكرر في بند منشور
    # (٣١/١٢ — طلب الأب) وكمان ممنوع جملة مقطوعة من نص صفحة أو سطر «بقلم» أو «التفاصيل في المصدر»
    for _it in keep:
        _kh = (_it.get("khulasa") or "").strip()
        if not _kh or _kh.startswith(FALLBACK_PREFIX):
            continue
        if _is_boilerplate(_kh, _it) or _kh_junk(_kh):
            _it["khulasa"] = ""
            stats["kh_boilerplate"] += 1
            log.append({"url": _it.get("url"), "title": (_it.get("title") or "")[:90],
                        "reason": "kh_junk_cleared"})
    stats["dalala_rejected"] = len(stats_pre_reject)
    log = stats_pre_reject[-20:] + log
    return keep, deferred[:60], stats, log[-40:]



def final_gates():
    """بوابات النشر كلها قبل أي push. يرجّع سبب المنع أو '' لو كله تمام."""
    try:
        import json as _j
        import text_clean as _tc
        import junk_gate as _jg
        import tri_gate as _tg
        import tri_repair as _trp
        import cross_dedupe as _cd
        import classify as _cl
    except Exception as e:
        print("GATES import fail %s" % str(e)[:80], file=sys.stderr)
        return ''
    path = os.path.join(HERE, "news.json")
    d = _j.load(open(path, encoding="utf-8"))
    items = d.get("items") or []
    if not items:
        return "مفيش بنود"

    # ١) تنضيف النص
    _snap = list(items)
    n_clean, bad_text = _tc.apply(items)
    diff_drops("text", _snap, items)
    # ٢) تفاصيل مكسورة/زحمة
    for it in items:
        it["_repaired"] = True
    _snap = list(items)
    dropped, cleared = _jg.apply(items)
    diff_drops("junk", _snap, items)
    for it in items:
        it.pop("_repaired", None)
    # ٣) تكرار التفاصيل/الشرح
    _snap = list(items)
    n_tri = _trp.apply(items)
    diff_drops("tri", _snap, items)
    # (٣١/١٢ — طلب الأب) سطر اللوج المطلوب: عدد الطبقات المكررة اللي اترفضت
    print('طبقات مكررة مرفوضة %d' % getattr(_trp, 'LAST_REMOVED', 0), file=sys.stderr)
    # ٣.٤) (٢/١) بنود مصر اللي نصها قصير: بنجيب نص الصفحة قبل البوابة بدل ما تتشال
    try:
        deep_egypt(items)
    except Exception as _e:
        print('DEEP EGYPT fail %s' % str(_e)[:90], file=sys.stderr)
    # ٣.٥) بوابة الطبقات (طلب الأب ١/١): ممنوع نص مقطوع، التلاتة لازم موجودين، وممنوع دلالة مكررة
    try:
        import layer_gate as _lg2
        _snap = list(items)
        items, _lg_stats = _lg2.apply(items)
        diff_drops("layers", _snap, items)
        print('LAYERS_JSON ' + _j.dumps(_lg_stats, ensure_ascii=False), file=sys.stderr)
    except Exception as _e:
        print('LAYERS gate fail %s' % str(_e)[:90], file=sys.stderr)
    try:
        _c = {}
        for it in items:
            _c[it.get("tab")] = _c.get(it.get("tab"), 0) + 1
        print("TABS after layers: " + " · ".join("%s %d" % (k, v) for k, v in sorted(_c.items())), file=sys.stderr)
    except Exception:
        pass
    # (٢/١ — قرار الأب: الفجوة أسوأ من بند ناقص) بنجمع البنود المخالفة نفسها عشان نشيلها
    # بدل ما نرمي النسخة كلها ونرجّع القديمة.
    _snap = list(items)
    _viol_items = [it for it in items if _tg.check_item(it)]
    diff_drops("quality", _snap, [it for it in items if it not in _viol_items])
    viol = _viol_items
    # ٤) التصنيف بالمحتوى
    for it in items:
        it["tab"] = _cl.classify(it)
    try:
        _c = {}
        for it in items:
            _c[it.get("tab")] = _c.get(it.get("tab"), 0) + 1
        print("TABS after classify: " + " · ".join("%s %d" % (k, v) for k, v in sorted(_c.items())), file=sys.stderr)
    except Exception:
        pass
    # ٥) العاجل: ٦ ساعات + مفيش نشرة + تاب من البند
    now = datetime.datetime.now(CAIRO)
    byu = {}
    for it in items:
        u = (it.get("url") or "").split("#")[0]
        if u:
            byu[u] = it.get("tab")
    brk = []
    for b in (d.get("breaking") or []):
        if is_newsletter(b.get("title") or ""):
            continue
        try:
            dt = datetime.datetime.fromisoformat(b.get("published"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=CAIRO)
            if (now - dt.astimezone(CAIRO)).total_seconds() > 6 * 3600:
                continue
        except Exception:
            continue
        t = byu.get((b.get("url") or "").split("#")[0])
        if not t:
            # (٢/١) بند عاجل مش في البنود المنشورة: تاب البناء القديم بيبقى غلط
            # (خبر إيراني مكتوب عليه «تاب مصر» في شريط عاجل) — بنصنفه بالمحتوى.
            try:
                t = _cl.classify({"title": b.get("title") or "", "summary": b.get("summary") or "",
                                  "details": "", "source": b.get("source") or ""})
            except Exception:
                t = ""
        if t:
            b["tabs"] = [t]
        brk.append(b)
    d["breaking"] = brk
    d["items"] = items
    _j.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # ٥.٥) احتياطي: ملخص المصدر الطويل يملى مكان التفاصيل الناقصة (محتوى حقيقي مش مخترع)
    _fill = 0
    try:
        import tri_gate as _tgf
    except Exception:
        _tgf = None
    for it in items:
        if (it.get("details") or "").strip():
            continue
        sm = (it.get("summary") or "").strip()
        # (٣١/١٢ — طلب الأب) ممنوع نملأ التفاصيل بملخص هو نفسه «نفهم إيه»
        if _tgf is not None and sm and (_tgf.pair_score(sm, it.get("khulasa") or "")[0] >= 0.35):
            continue
        if len(sm) >= 80:
            it["details"] = sm
            it["details_source"] = it.get("source") or ""
            _fill += 1
    if _fill:
        print("GATES: تفاصيل من الملخص %d" % _fill, file=sys.stderr)
    d["items"] = items
    _j.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # ٦) التكرار بين النهاردة/الأسبوع/أمس
    try:
        r = _cd.run()
        left = r.get("left", 0)
    except Exception as e:
        left = 0
        print("GATES cross_dedupe skip %s" % str(e)[:60], file=sys.stderr)

    # (٣١/١٢) محاولة تفاصيل تانية قبل البوابة — بتنجح في بنود كتير وبتفرق في نسبة الـ٧٥٪
    try:
        import subprocess as _spd
        _spd.run([sys.executable, os.path.join(HERE, "details.py")], timeout=70,
                 env=dict(os.environ, DETAILS_BUDGET="40", DETAILS_MAX="120"),
                 stdout=_spd.DEVNULL, stderr=_spd.DEVNULL)
        _d2 = _j.load(open(path, encoding="utf-8"))
        items = _d2.get("items") or items
    except Exception as _e:
        print("GATES details retry skip %s" % str(_e)[:60], file=sys.stderr)
    # (٣١/١٢ — قرار الأب) أي بند من غير تفاصيل لازم ياخد «خلفية» قبل البوابة
    try:
        import subprocess as _spb
        for _scr in ("background.py", "bg_extra.py"):
            _spb.run([sys.executable, os.path.join(HERE, _scr)], timeout=90,
                     stdout=_spb.DEVNULL, stderr=_spb.DEVNULL)
    except Exception as _e:
        print("GATES background skip %s" % str(_e)[:60], file=sys.stderr)
    # (٣١/١٢) الأرقام بتتحسب من الملف النهائي بعد cross_dedupe، مش من قايمة قبل التنضيف
    try:
        _fin = _j.load(open(path, encoding="utf-8"))
        items = _fin.get("items") or items
    except Exception:
        pass
    # (٣١/١٢ — طلب الأب) باس تاني للبوابة بعد التعبئة والخلفية: التكرار ممكن يرجع من الخطوات اللي بعدها
    try:
        import tri_repair as _trp2
        import tri_gate as _tg2
        _n2 = _trp2.apply(items)
        print('طبقات مكررة مرفوضة %d' % getattr(_trp2, 'LAST_REMOVED', 0), file=sys.stderr)
        _viol2 = [x for x in (_tg2.check_item(it) for it in items) if x]
        if _viol2:
            print('WARN تكرار طبقات باقي %d' % len(_viol2), file=sys.stderr)
        if _n2:
            d["items"] = items
            _j.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception as _e:
        print('tri pass2 skip %s' % str(_e)[:60], file=sys.stderr)
    # (٣١/١٢ — طلب الأب) أي بند «التفاصيل» بتاعته أقل من ٤٠ حرف أو فاضية → يتشال من النشر
    # (٢/١ — قرار الأب: تغطية مصرية أوسع) البند المصري اللي استخراج تفاصيله طلع قصير
    # لكن ملخصه من المصدر طويل، بنستخدم الملخص كتفاصيل بدل ما البند يتشال.
    _rescued = 0
    for _i in items:
        if _i.get("tab") == "egypt" and len((_i.get("details") or "").strip()) < 40:
            _s2 = (_i.get("summary") or "").strip()
            if len(_s2) >= 100:
                _i["details"] = _s2
                _i["details_source"] = _i.get("source") or ""
                _rescued += 1
    if _rescued:
        print("GATES: أنقذت %d بند مصري بملخص المصدر كتفاصيل" % _rescued, file=sys.stderr)
        d["items"] = items
        _j.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    _nodet = [i for i in items if len((i.get("details") or "").strip()) < 40]
    if _nodet:
        items = [i for i in items if len((i.get("details") or "").strip()) >= 40]
        d["items"] = items
        _j.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print('بنود بلا تفاصيل اتشالت %d' % len(_nodet), file=sys.stderr)
    # (٣١/١٢ — قرار الأب) البند اللي لسه مفيش له تفاصيل ولا خلفية ميتنشرش أصلاً
    _empty = [i for i in items if not i.get("details") and not i.get("background")]
    if _empty:
        items = [i for i in items if i.get("details") or i.get("background")]
        d["items"] = items
        _j.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("GATES: شلت %d بند بدون أي محتوى" % len(_empty), file=sys.stderr)
    # (٢/١) الضبط النهائي (حد أدنى ٥ لكل تاب · سقف القصة · طقس يومي · أسواق) بيتطبق
    # قبل حساب البوابة، عشان الأرقام اللي البوابة بتحكم بيها هي أرقام اللي هينشر فعلاً.
    try:
        import final_fix as _ffp
        _ffp.run()
        _dp = _j.load(open(path, encoding="utf-8"))
        items = _dp.get("items") or items
        d["items"] = items
    except Exception as _e:
        print("final_fix(pre-gate) skip %s" % str(_e)[:60], file=sys.stderr)
    det = sum(1 for i in items if i.get("details"))
    # (٣١/١٢ — قرار الأب) «بدون محتوى» = مفيش تفاصيل ولا خلفية (الشرح لوحده مش كفاية)
    none = sum(1 for i in items if not i.get("details") and not i.get("background"))
    print("GATES: نص %d · متكرر-شرح %d · مخالف-شرح %d · تكرار-صفحات %d · تفاصيل %d/%d · بدون محتوى %d · عاجل %d"
          % (n_clean, n_tri, len(viol), left, det, len(items), none, len(brk)), file=sys.stderr)
    # (٣١/١٢ — قرار الأب) الجمدان أسوأ من بند ناقص: لو اللي منشور عدّى ١٥ دقيقة، البوابات بتتحول لتحذير
    _prev = os.path.join(HERE, ".news_prev.json")
    try:
        _age_min = (time.time() - os.path.getmtime(_prev)) / 60.0
    except Exception:
        _age_min = 999
    # (٣١/١٢) العمر الحقيقي = generated_at بتاع النسخة المنشورة، مش وقت الـcheckout.
    # الـcheckout بيكتب news.json جديد كل run، فmtime كان بيخلي العمر صفر والبوابات صارمة
    # حتى واللايف واقف من ساعة.
    try:
        _pg = json.load(open(_prev, encoding="utf-8")).get("generated_at") or ""
        _pdt = datetime.datetime.fromisoformat(_pg)
        if _pdt.tzinfo is None:
            _pdt = _pdt.replace(tzinfo=NOW.tzinfo)
        _age_min = (NOW - _pdt).total_seconds() / 60.0
    except Exception:
        pass
    _stale = _age_min > 15
    if _stale:
        print("GATES: النسخة المنشورة عمرها %.0f دقيقة — البوابات تحذير مش منع" % _age_min, file=sys.stderr)
    if viol:
        try:
            _drop = set(id(x) for x in viol)
            items = [i for i in items if id(i) not in _drop]
            d["items"] = items
            _j.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print("GATES FIX: شلت %d بند فيه تكرار تفاصيل/شرح — النسخة بتنشر" % len(viol), file=sys.stderr)
            viol = []
        except Exception as _e:
            print("GATES FIX fail %s" % str(_e)[:60], file=sys.stderr)
            if not _stale:
                return "تكرار بين التفاصيل والشرح في %d بند" % len(viol)
    if left:
        if _stale:
            print("GATES WARN: تكرار بين الصفحات %d — بننشر برضه" % left, file=sys.stderr)
        else:
            return "تكرار بين الصفحات %d" % left
    # (٣١/١٢ — قرار الأب) بوابة نسبة: ≥٧٥٪ من البنود عندها تفاصيل، وحد أدنى مطلق ٥٥
    ratio = (det / len(items)) if items else 0
    # (٢/١) أرضية الـ٤٥ بند بتتقارن بالنسخة المنشورة: لو المنشور أصلاً أقل من كده،
    # النسخة الجديدة مش أسوأ منه ومينفعش تتحجب.
    _prev_n = 0
    try:
        _prev_n = len(json.load(open(_prev, encoding="utf-8")).get("items") or [])
    except Exception:
        _prev_n = 0
    _floor = min(45, _prev_n) if _prev_n else 45
    if det < _floor or ratio < 0.75:      # (٣١/١٢ — قرار الأب) النسبة هي الحاكمة، و٤٥ صمام أمان
        if _stale:
            print("GATES WARN: التفاصيل %d/%d (%.0f%%) تحت الشرط — بننشر برضه عشان مفيش جمدان"
                  % (det, len(items), ratio * 100), file=sys.stderr)
        else:
            return "التفاصيل %d/%d (%.0f%%) أقل من الشرط (٤٥ بند و٧٥%%)" % (det, len(items), ratio * 100)
    if none and not _stale:
        return "%d بند بدون محتوى" % none
    # (٣١/١٢ — طلب الأب) تاب فاضي مش مقبول — بعد الدمج كمان
    _tc7 = {}
    for _i in items:
        _tc7[_i.get("tab")] = _tc7.get(_i.get("tab"), 0) + 1
    _zero = [t for t in ("egypt", "world", "sport", "markets", "stocks", "weather", "global")
             if not _tc7.get(t)]
    print("GATES TABS: " + " · ".join("%s %d" % (t, _tc7.get(t, 0)) for t in
          ("egypt", "world", "sport", "markets", "stocks", "weather", "global")), file=sys.stderr)
    # (٢/١ — تقرير الأب ١٠:٤٣) تاب فاضي مش سبب لرمي النسخة الجديدة كلها وارجاع نسخة أقدم بساعات:
    # بنكمّل التاب الفاضي من النسخة المنشورة قبلها (بنود حقيقية سبق نشرها) وبنسيبه ينشر.
    if _zero:
        try:
            _prevpub = (json.load(open(_prev, encoding="utf-8")) or {}).get("items") or []
            _urls = {(i.get("url") or "").split("#")[0] for i in items}
            _added = {}
            for _t in _zero:
                _pool = [p for p in _prevpub if p.get("tab") == _t]
                _pool.sort(key=lambda x: x.get("published") or "", reverse=True)
                _n = 0
                for p in _pool[:8]:
                    u = (p.get("url") or "").split("#")[0]
                    if u and u in _urls:
                        continue
                    items.append(p)
                    if u:
                        _urls.add(u)
                    _n += 1
                if _n:
                    _added[_t] = _n
            if _added:
                d["items"] = items
                _j.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                print("GATES FILL: كمّلت تابات فاضية %s — النسخة بتنشر" % _added, file=sys.stderr)
                _tc7 = {}
                for _i in items:
                    _tc7[_i.get("tab")] = _tc7.get(_i.get("tab"), 0) + 1
                _zero = [t for t in _zero if not _tc7.get(t)]
        except Exception as _e:
            print("GATES FILL fail %s" % str(_e)[:60], file=sys.stderr)
    if _zero and not _stale:
        return "تاب فاضي: %s" % " · ".join(_zero)
    if _zero:
        print("GATES WARN: تابات فاضية %s — بننشر برضه (اللايف قديم)" % _zero, file=sys.stderr)
    return ""


def main():
    curated = {}
    cp = os.path.join(HERE, "curated.json")
    if os.path.exists(cp):
        curated = json.load(open(cp, encoding="utf-8"))

    cands = []
    # (٣١/١٢ — طلب الأب) الفيدات المباشرة الأول وقبل جوجل نيوز: النشرة تبقى مستقلة عن جوجل.
    def one_feed(spec):
        u, src, tab, off = spec
        try:
            return [(src, tab, off, it) for it in parse_rss(get(u, timeout=10))]
        except Exception as e:
            return [("__err__", src, str(e)[:60], None)]

    _feed_counts = {}
    _direct_n = 0
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=8) as ex:
        for chunk in ex.map(one_feed, DIRECT):
            for src, tab, off, it in chunk:
                if src == "__err__":
                    print("feed fail", tab, off, file=sys.stderr)
                    continue
                it["tab"] = tab; it["google"] = False; it["src"] = src; it["off"] = off
                cands.append(it)
                _direct_n += 1
                _feed_counts[src] = _feed_counts.get(src, 0) + 1
    for _hu, _hs, _ht, _hp in HTML_FEEDS:
        _hits = scrape_jsonld(_hu, _hs, _ht) if _hp == "jsonld" else scrape_list(_hu, _hs, _ht, _hp)
        for _it in _hits:
            cands.append(_it)
        _direct_n += len(_hits)
        _feed_counts[_hs] = _feed_counts.get(_hs, 0) + len(_hits)
        print("SCRAPE %s: %d بند" % (_hs, len(_hits)), file=sys.stderr)
    print("FEEDS direct: %d بند من %d فيد (شغال %d)"
          % (_direct_n, len(DIRECT), len(_feed_counts)), file=sys.stderr)
    if _feed_counts:
        print("FEEDS per-source: " + " · ".join(
            "%s %d" % (k, v) for k, v in sorted(_feed_counts.items(), key=lambda x: -x[1])),
            file=sys.stderr)

    # (٣١/١٢ — طلب الأب) توزيع الاستعلامات على ٤ دورات + backoff ٣٠ دقيقة لأي 429/503،
    # وجوجل نيوز يتخطى تمامًا لو الفيدات المباشرة كفاية.
    _bo = {}
    try:
        _bo = json.load(open(os.path.join(HERE, "news.json"), encoding="utf-8")).get("q_backoff") or {}
    except Exception:
        _bo = {}
    _nowts = NOW.timestamp()
    _bo = {k: v for k, v in _bo.items() if isinstance(v, (int, float)) and v > _nowts}
    _bo_new = {}
    _rot = int(_nowts // 600) % QUERY_ROTATION
    _sel = [q for _i, q in enumerate(_ALL_QUERIES) if _i % QUERY_ROTATION == _rot]
    _bo_skipped = [q for q in _sel if _bo.get(q[0])]
    _sel = [q for q in _sel if not _bo.get(q[0])]
    # (٣١/١٢ — طلب الأب) التابات السبعة كلها لازم يبقى فيها بنود: لو تاب ناقص، استعلاماته
    # بتشتغل مهما كانت الدورة، حتى لو الفيدات المباشرة غرقانة.
    _TABS7 = ("egypt", "world", "sport", "markets", "stocks", "weather", "global")
    _tabc = {}
    for _c in cands:
        _tabc[_c.get("tab")] = _tabc.get(_c.get("tab"), 0) + 1
    _thin = [t for t in _TABS7 if _tabc.get(t, 0) < 8]
    if _direct_n >= 60 and not _thin:
        print("GOOGLE SKIP: الفيدات المباشرة جابت %d بند وكل التابات مليانة — مش محتاجين جوجل نيوز"
              % _direct_n, file=sys.stderr)
        _sel = []
    elif _thin:
        _sel = [q for _i, q in enumerate(_ALL_QUERIES)
                if (_i % QUERY_ROTATION == _rot) or (q[1] in _thin)]
        print("GOOGLE THIN: تابات ناقصة %s — استعلاماتها بتشتغل (بدون دوران)" % _thin, file=sys.stderr)
    QUERIES[:] = _sel
    print("QUERIES: دورة %d/%d · %d استعلام من %d · متخطّى بـbackoff %d"
          % (_rot + 1, QUERY_ROTATION, len(_sel), len(_ALL_QUERIES), len(_bo_skipped)),
          file=sys.stderr)
    # (٢٩/١٢ — قرار الأب) ٣ إعادات بتباعد أسّي على 503/429 بدل ما المصدر يفشل من أول موجة،
    # والاستعلامات بتتوزّع على دفعات صغيرة بينها وقفة بدل ما ١٥ مصدر يضربوا جوجل في ٤٠ ثانية.
    _RETRY_DELAYS = ()   # (٣١/١٢) محاولة واحدة: الفشل بيروح backoff ٣٠ دقيقة بدل ٤ محاولات ورا بعض
    _Q_T0 = time.time()
    _Q_BUDGET = 150.0   # سقف زمني لمرحلة الاستعلامات كلها — الإعادات ما تعلّقش الـrun
    def _transient(msg):
        m = (msg or "").lower()
        return ("503" in m) or ("429" in m) or ("timed out" in m) or ("timeout" in m) or ("empty feed" in m)

    def one_query(spec):
        q, tab = spec
        u = "https://news.google.com/rss/search?q=%s&hl=ar&gl=EG&ceid=EG:ar" % urllib.parse.quote(q)
        _last = "empty feed"
        for _try in range(len(_RETRY_DELAYS) + 1):
            try:
                _its = parse_rss(get(u, timeout=9))
            except Exception as e:
                _its = None
                _last = str(e)[:60]
            if _its:
                return [(tab, it) for it in _its[:10]]
            if _its is not None:
                # جوجل بترد 200 بجسم فاضي/صفحة تهدئة وقت الـ429 — من غير الاستثناء ده الدورة بتطلع رقيقة في صمت
                _last = _last if _last and _last != "empty feed" else "empty feed"
            if _try >= len(_RETRY_DELAYS):
                break
            if not _transient(_last):
                break
            if (time.time() - _Q_T0) > _Q_BUDGET:
                break
            time.sleep(_RETRY_DELAYS[_try])
        return [("__err__", (q, _last))]

    _failed = []
    from concurrent.futures import ThreadPoolExecutor as _TPE
    _QBATCH = 3
    _qbatches = [QUERIES[i:i + _QBATCH] for i in range(0, len(QUERIES), _QBATCH)]
    for _bi, _qb in enumerate(_qbatches):
        if _bi:
            time.sleep(2)          # وقفة بين الدفعات — السبب الجذري لموجة الـ503
        with _TPE(max_workers=2) as ex:
            for chunk in ex.map(one_query, _qb):
                for tab, it in chunk:
                    if tab == "__err__":
                        print("q fail", it[0], it[1], file=sys.stderr)
                        if _transient(it[1]):
                            _bo_new[it[0]] = _nowts + 1800   # ٣٠ دقيقة برة الدورات
                        else:
                            _failed.append(it[0])
                        continue
                    it["tab"] = tab; it["google"] = True; cands.append(it)

    # fallback 1: إعادة محاولة واحدة للاستعلامات اللي فشلت (429/تهدئة جوجل) بعد وقفة قصيرة
    if _failed and len(_failed) < len(QUERIES):
        _fset = set(_failed)
        _retry = [(q, t) for q, t in QUERIES if q in _fset]
        print("q retry %d after pause" % len(_retry), file=sys.stderr)
        time.sleep(20)
        try:
            with _TPE(max_workers=3) as ex:
                for chunk in ex.map(one_query, _retry):
                    for tab, it in chunk:
                        if tab == "__err__":
                            print("q retry fail", it[0], it[1][:40], file=sys.stderr)
                            continue
                        it["tab"] = tab; it["google"] = True; cands.append(it)
        except Exception as _e:
            print("q retry skip", _e, file=sys.stderr)


    # فلترة وتوحيد العناوين
    seen = set(); pool = []
    # (٣١/١٢ — طلب الأب) شغل الـscrapers ما يضيعش: عند تكرار نفس الخبر، الفيد/الصفحة
    # المباشرة بتكسب على نسخة جوجل (كانت جوجل بتكسب لأن وقتها أدق فبتاخد الـdedupe).
    cands.sort(key=lambda x: (1 if x.get("google") else 0,
                              -(x["pub"].timestamp() if x["pub"] else 0)))
    for c in cands:
        if not c["pub"]: continue
        # (٣١/١٢) فلتر العمر بدري: كان بيتفلتر جوه build_item، فالدور في الترشيح
        # كان بيضيع على بنود قديمة والتاب يطلع فاضي/نحيف.
        try:
            if (NOW - c["pub"].astimezone(CAIRO)).total_seconds() / 3600.0 > MAX_AGE_HOURS:
                continue
        except Exception:
            pass
        if FILLER.search(c["title"]) and c.get("tab") != "weather":
            continue
        if SKIP.search(c["title"]):
            _txt = c["title"] + " " + (c.get("summary") or "")
            if c.get("tab") != "sport" and SPORT_STRONG.search(c["title"]) and not NOT_SPORT.search(_txt):
                c["tab"] = "sport"
            else:
                continue
        if bad_url(c.get("url")): continue
        # (٢/١ — ملاحظة المراجعة) فيد رياضي فيه بند عنوانه مش رياضي = خبر عالمي دخل التاب
        # غلط (زي «إسرائيل تحذر مواطنيها» في تاب رياضة) → يتنقل لعالم بدل ما يتحسب رياضة.
        if c.get("tab") == "sport" and not SPORT_KW.search(c["title"]):
            c["tab"] = "world"
        key = re.sub(r"[^\u0600-\u06FFA-Za-z0-9]", "", c["title"])[:45]
        if key in seen: continue
        seen.add(key)
        pool.append(c)

    # اختيار متوازن: دورة بين المصادر، الأهم أولًا، وبحد أقصى لكل مصدر
    _pool_tabs = {}
    for _c in pool:
        _pool_tabs[_c["tab"]] = _pool_tabs.get(_c["tab"], 0) + 1
    print("POOL: %d بند بعد الفلترة · %s" % (len(pool), " · ".join(
        "%s %d" % (k, v) for k, v in sorted(_pool_tabs.items(), key=lambda x: -x[1]))),
        file=sys.stderr)
    items = []
    for tab, quota in (("egypt", 32), ("world", 14), ("sport", 12), ("markets", 14), ("stocks", 12),
                       ("weather", 8), ("global", 10)):
        by_src = {}
        for c in pool:
            if c["tab"] != tab: continue
            # (٣١/١٢) بنود صفحات الأقسام المصرية ملهاش ملخص وقت الترشيح، ففلتر الكلمات
            # المصري كان بيرميها كلها. مصدرها قسم مصري = تبقى مصر.
            if not (c.get("eg_src") and tab == "egypt") and not tab_ok(c, tab): continue
            by_src.setdefault(norm_src(c["src"]) or "مصادر أخرى", []).append(c)
        for k in by_src:
            # (٣١/١٢) الفيدات المباشرة الأول — جوجل نيوز مكمّل بس
            # (١/١ — طلب الأب) الحدث الكبير ميتزحزش بالحصص: بنود «عاجل» بالتصنيف
            # بتاخد الدور الأول جوه مصدرها، فمش بيطلع من التطبيق بعد ساعات.
            def _big_boost(c):
                try:
                    import notify_policy as _NPb
                    return 0 if _NPb.urgency(c.get("title") or "") == "urgent" else 1
                except Exception:
                    return 1
            by_src[k].sort(key=lambda c: (_big_boost(c), 1 if c.get("google") else 0, -score_of(c)))
        # (٣١/١٢ — طلب الأب) المصادر اللي فيها بنود مباشرة بتاخد الدور الأول،
        # فجوجل يبقى مكمّل فعلاً (كان بياخد نص البنود لأن أسماء ناشريه كتير).
        # (٣١/١٢) بنود صفحات الأقسام (scrapers) بتاخد أول الأدوار — كانت بتتزحم بره
        # حصة التاب لأن المصادر المباشرة كتير.
        order = sorted(by_src, key=lambda k: (0 if any(c.get("eg_src") for c in by_src[k])
                                              else (1 if any(not c.get("google") for c in by_src[k]) else 2),
                                              -score_of(by_src[k][0])))
        if tab == "egypt":
            print("EGYPT sources before: %d · candidates %d · %s" % (
                len(order), sum(len(v) for v in by_src.values()),
                " · ".join("%s %d" % (k, len(by_src[k])) for k in order[:12])), file=sys.stderr)
        taken = {k: 0 for k in order}
        got = 0
        # (٣١/١٢ — طلب الأب) تاب مصر: بنحجز أول ٦ أماكن لبنود صفحات الأقسام (scrapers)
        # قبل التوزيع العام، عشان شغلهم ما يضيعش وسط ١٦ مصدر.
        if tab == "egypt":
            _sc_srcs = [k for k in order if any(c.get("eg_src") for c in by_src[k])]
            _pre = 0
            while _pre < 12 and got < quota:
                _moved = False
                for k in _sc_srcs:
                    if _pre >= 12 or got >= quota or not by_src[k]:
                        continue
                    _item = build_item(by_src[k].pop(0), curated)
                    if not _item:
                        continue
                    items.append(_item)
                    taken[k] += 1
                    got += 1
                    _pre += 1
                    _moved = True
                if not _moved:
                    break
            print("EGYPT scraped reserved: %d بند" % _pre, file=sys.stderr)
        while got < quota:
            progressed = False
            for k in order:
                if got >= quota: break
                _mps = EGYPT_MAX_PER_SOURCE if tab == "egypt" else MAX_PER_SOURCE
                if taken[k] >= _mps or not by_src[k]: continue
                item = build_item(by_src[k].pop(0), curated)
                if not item: continue
                items.append(item); taken[k] += 1; got += 1; progressed = True
            if not progressed:
                if tab == "egypt":
                    print("EGYPT stopped: got %d/%d · مصادر مستهلكة %d" % (
                        got, quota, sum(1 for k in order if taken[k] >= MAX_PER_SOURCE or not by_src[k])),
                        file=sys.stderr)
                break

    # (٣١/١٢ — طلب الأب) لو الدورة طلعت أقل من ٦٠ بند والفيدات عندها كفاية، بنكمّل من الباقي
    # بدل ما الـTHROTTLED يجمّد النشرة.
    if len(items) < 60:
        _have = {(i.get("url") or "").split("#")[0] for i in items}
        _srcc = {}
        for _i in items:
            _srcc[_i.get("source")] = _srcc.get(_i.get("source"), 0) + 1
        _left = [c for c in pool if (c.get("url") or "").split("#")[0] not in _have]
        _left.sort(key=lambda c: (1 if c.get("google") else 0, -score_of(c)))
        _added = 0
        for c in _left:
            if len(items) >= 80:
                break
            if not tab_ok(c, c["tab"]):
                continue
            _sk = norm_src(c.get("src")) or "مصادر أخرى"
            if _srcc.get(_sk, 0) >= MAX_PER_SOURCE + 2:
                continue
            _it = build_item(c, curated)
            if not _it:
                continue
            items.append(_it)
            _srcc[_sk] = _srcc.get(_sk, 0) + 1
            _added += 1
        print("TOPUP: زوّدنا %d بند — الإجمالي %d" % (_added, len(items)), file=sys.stderr)

    try:
        bt = source_breaking_titles()
        if bt:
            keys = list(bt.keys())
            for it in items:
                k = re.sub(r"[^\u0600-\u06FFA-Za-z0-9]", "", it["title"])[:40]
                if k in bt:
                    it["breaking"] = True
                    continue
                # نفس الخبر بعنوان مختلف شوية: مطابقة بأول ٢٢ حرف
                head = k[:22]
                if len(head) >= 14 and any(b.startswith(head) or k.startswith(b[:22]) for b in keys):
                    it["breaking"] = True
            # (٣٠/١٢) فيد العاجل عند اليوم السابع بيحط تشكيل الفرق والمواعيد،
            # فطلع إشعار «عاجل: تشكيل مانشستر يونايتد». دي حشو رياضي مش عاجل:
            # بنشيلها من العاجل بس، والخبر نفسه بيفضل في التاب عادي.
            for it in items:
                if it.get("breaking") and _brk_filler(it.get("title") or ""):
                    it["breaking"] = False
            print("breaking flagged", sum(1 for i in items if i.get("breaking")), file=sys.stderr)
    except Exception as e:
        print("breaking match fail", e, file=sys.stderr)
    manual_breaking = apply_manual_breaking(items)
    try:
        _man = json.load(open(os.path.join(HERE, "breaking.json"), encoding="utf-8"))
        _n = len((_man.get("items") if isinstance(_man, dict) else _man) or [])
        if _n and not manual_breaking:
            print("WARN manual breaking: %d entries, 0 matched current items" % _n, file=sys.stderr)
    except Exception:
        pass
    items.sort(key=lambda i: i["published"], reverse=True)
    _pre_gate_n = len(items)
    _pre_gate_srcs = len({i.get("source") for i in items})
    _n_g = sum(1 for i in items if i.get("google"))
    _n_d = len(items) - _n_g
    _g_raw = sum(1 for c in cands if c.get("google"))
    # (٣١/١٢ — طلب الأب) بنود الـscrapers ما تضيعش: كام واحد منهم في الإصدار وكام لسه معلّق
    try:
        _sc_urls = {(c.get("url") or "").split("#")[0] for c in cands if c.get("eg_src")}
        _in_ed = {(i.get("url") or "").split("#")[0] for i in items}
        _sc_in = len(_sc_urls & _in_ed)
        _pool_urls = {(c.get("url") or "").split("#")[0] for c in pool if c.get("eg_src")}
        _cands_urls = {(c.get("url") or "").split("#")[0] for c in cands if c.get("eg_src")}
        print("SCRAPED pending %d (في الإصدار %d من %d) · في الـpool %d · في الـcands %d"
              % (len(_sc_urls) - _sc_in, _sc_in, len(_sc_urls), len(_pool_urls), len(_cands_urls)),
              file=sys.stderr)
    except Exception as _e:
        print("SCRAPED count skip", _e, file=sys.stderr)
    print("DROPS: " + (" · ".join("%s %d" % (k, v) for k, v in sorted(DROP_REASONS.items(), key=lambda x: -x[1])) or "لا شيء"),
          file=sys.stderr)
    print("HEALTH tabs (مباشر/إجمالي): " + " · ".join(
        "%s %d/%d" % (t, sum(1 for i in items if i.get("tab") == t and not i.get("google")),
                       sum(1 for i in items if i.get("tab") == t))
        for t in ("egypt", "world", "sport", "markets", "stocks", "weather", "global")), file=sys.stderr)
    print("HEALTH: مباشر %d (%.0f%%) · جوجل %d · إجمالي %d · مصادر %d · فيدات شغالة %d/%d · جوجل خام %d بند من %d استعلام"
          % (_n_d, (100.0 * _n_d / len(items)) if items else 0.0, _n_g, len(items), _pre_gate_srcs,
             len(_feed_counts), len(DIRECT), _g_raw, len(QUERIES)), file=sys.stderr)
    items, _deferred_items, _explain_stats, _explain_log = apply_explain_gate(items)
    breaking = merge_breaking([i for i in items if i.get("breaking")])
    breaking.sort(key=lambda i: i["published"], reverse=True)
    breaking = breaking[:12]
    # (٣١/١٢ — طلب الأب) كل بند عاجل بيسيب سطر في لوج الـrun — السكوت التام = عطل
    for _b in breaking:
        print("BRK: %s · %s · %s · notify=push_send" % ((_b.get('title') or '')[:70],
              _b.get('published'), _b.get('tab')), file=sys.stderr)
    print("BRK total: %d بند عاجل في الإصدار" % len(breaking), file=sys.stderr)
    markets = []
    try:
        g = json.loads(get("https://api.gold-api.com/price/XAU"))
        gp = float(g["price"])
        markets.append({"label": "الذهب عالميًا", "value": "$%s" % format(round(gp, 2), ",.2f"),
                        "sub": "الأونصة • %s" % NOW.strftime("%H:%M"), "wide": True})
        try:
            fx = json.loads(get("https://open.er-api.com/v6/latest/USD"))
            egp = float(fx["rates"]["EGP"])
            markets.append({"label": "الدولار (سعر مرجعي)", "value": "%s ج" % format(round(egp, 2), ",.2f"),
                            "sub": "USD/EGP • سعر مرجعي يومي"})
            markets.append({"label": "الذهب عيار 21 (تقريبي)",
                            "value": "≈ %s ج" % format(round((gp / 31.1034768 * 0.875 * egp) / 5) * 5, ",.0f"),
                            "sub": "الجرام • محسوب من الأونصة والدولار"})
        except Exception as e:
            print("fx fail", e, file=sys.stderr)
    except Exception as e:
        print("gold fail", e, file=sys.stderr)

    daily = curated.get("daily") or None
    if daily:
        daily = dict(daily)
        for k in ("card_dalala", "card_khulasa"):
            if curated.get("daily", {}).get(k):
                daily[k] = curated["daily"][k]
    payload = {"generated_at": NOW.isoformat(), "markets": markets, "breaking": breaking,
               "breaking_manual": manual_breaking, "daily": daily,
               "top3": pick_top3(items, curated),
               "markets_note": "أسعار لحظة آخر تحديث للموقع. الذهب من gold-api، والدولار سعر مرجعي، وسعر الجرام محسوب تقريبيًا.",
               "explain": _explain_stats, "explain_log": _explain_log,
               "deferred": _deferred_items,
               "items": items}
    # (٣١/١٢) حالة الـbackoff بتتنقل للدورة الجاية جوه news.json (الوركفلوه بيكومّته).
    payload["q_backoff"] = {k: v for k, v in dict(_bo, **_bo_new).items() if v > _nowts}
    clean_data.clean_news(payload)
    dg_n = build_digest()
    try:
        _dg = json.load(open(os.path.join(HERE, "digest.json"), encoding="utf-8"))
        _per = {}
        for _it in (_dg.get("items") or []):
            _t = _it.get("tab")
            if _t and _t not in _per:
                _per[_t] = _it
        payload["digest"] = _per
    except Exception as e:
        print("digest map fail", e, file=sys.stderr)
    # English version removed - Arabic only
    # تصنيف صريح على التابات + منع تكرار نفس الواقعة بين تابين (قبل الكتابة)
    try:
        import classify as _cl
        _its = payload.get("items") or []
        for _it in _its:
            _new = _cl.classify(_it)
            if _new and _new != _it.get("tab"):
                _it["tab"] = _new
        _drop = set()
        for _i in range(len(_its)):
            _a = _its[_i]
            if not _a.get("url"):
                continue
            for _j in range(_i + 1, len(_its)):
                _b = _its[_j]
                if not _b.get("url") or _a.get("tab") == _b.get("tab"):
                    continue
                if _cl.similar(_cl._t(_a), _cl._t(_b)) >= 0.72:
                    _loser = _b if _cl.PRIORITY.get(_a.get("tab"), 9) <= _cl.PRIORITY.get(_b.get("tab"), 9) else _a
                    _drop.add(id(_loser))
        if _drop:
            payload["items"] = [x for x in _its if id(x) not in _drop]
            items = payload["items"]
    except Exception as _e:
        print("classify skip", _e, file=sys.stderr)
    # توحيد تاب العاجل مع تاب البند في items — بعد classify، لأنه هو اللي بيحسم التاب النهائي.
    # (٢٧/١٢ — «إسرائيل على حافة الانفجار»: items=world وbreaking=egypt، فطلع في شريط عاجل تاب مصر.)
    payload["breaking"] = [b for b in (payload.get("breaking") or [])
                           if not _brk_filler(b.get("title") or "")]
    for _b in (payload.get("breaking") or []):
        _u = (_b.get("url") or "").split("#")[0]
        _tabs = []
        for _i in items:
            _iu = (_i.get("url") or "").split("#")[0]
            if _iu == _u or _brk_same(_b.get("title") or "", _i.get("title") or ""):
                _t = _i.get("tab")
                if _t and _t not in _tabs:
                    _tabs.append(_t)
        if _tabs:
            _b["tabs"] = _tabs
            if _b.get("tab") not in _tabs:
                _b["tab"] = _tabs[0]

    # العتبة على عدد الكروت اللي وصلت من المصادر (قبل بوابة الشرح) — عشان التأجيل ما يتقريش كـthrottle
    if _explain_stats.get("dalala_untied"):
        print("GATE dalala_untied=%d — الإصدار ما بيتكتبش" % _explain_stats["dalala_untied"], file=sys.stderr)
        sys.exit(2)
    _srcs = _pre_gate_srcs
    # (٣١/١٢) لما جوجل نيوز يتخطى، المصادر بتبقى الفيدات المباشرة بس — فشرط ٣٠ مصدر
    # كان بيجمّد إصدار كامل (٧٠ بند من ١٥ مصدر). الشرط دلوقتي: ٦٠ بند + ١٠ مصادر على الأقل.
    _srcs_ok = (_srcs >= 30) or (_pre_gate_n >= 60 and _srcs >= 10)
    if (not _srcs_ok) or _pre_gate_n < 60:
        # (٣١/١٢ — طلب الأب) سقف عمر اللايف ١٥ دقيقة: لو اللي منشور عدّى السقف، أي حاجة
        # بتمنع النشر تتلغى. بندمج الجديد مع بنود النسخة المنشورة (بتفاصيلها وخلفيتها)
        # وبننشر، وبنسجّل تحذير. الجمدان أسوأ من نشرة أنحف.
        _merged = 0
        _live_age = 999.0
        try:
            _lp = os.path.join(HERE, "news.json")
            _lprev = json.load(open(_lp, encoding="utf-8"))
            _lg = _lprev.get("generated_at") or ""
            _ldt = datetime.datetime.fromisoformat(_lg)
            if _ldt.tzinfo is None:
                _ldt = _ldt.replace(tzinfo=NOW.tzinfo)
            _live_age = (NOW - _ldt).total_seconds() / 60.0
        except Exception:
            _lprev = {}
        if _live_age > 15:
            _seen = set()
            for _i in items:
                _seen.add((_i.get("url") or "").split("#")[0])
                _seen.add(re.sub(r"\s+", " ", (_i.get("title") or "")).strip())
            for _pi in (_lprev.get("items") or []):
                _u = (_pi.get("url") or "").split("#")[0]
                _t = re.sub(r"\s+", " ", (_pi.get("title") or "")).strip()
                if not _u or _u in _seen or (_t and _t in _seen):
                    continue
                items.append(_pi)
                _seen.add(_u)
                if _t:
                    _seen.add(_t)
                _merged += 1
            payload["items"] = items
            print("THROTTLED WARN: items %d sources %d — اللايف عمره %.0f دقيقة، دمجنا %d بند قديم وبننشر (سقف الـ١٥ دقيقة)"
                  % (_pre_gate_n, _srcs, _live_age, _merged), file=sys.stderr)
        else:
            print("THROTTLED items %d sources %d — مش بنكتب news.json والنسخة السليمة القديمة بتفضل على اللايف (عمرها %.0f دقيقة)"
                  % (_pre_gate_n, _srcs, _live_age), file=sys.stderr)
            sys.exit(2)
    # (١/١ — طلب الأب) تاب مصر = حدث مصري بس · وبند واحد = حدث واحد
    try:
        import re as _re2
        _EG = _re2.compile(r'(\bمصر\b|\bمصري\b|\bمصرية\b|\bالمصرية\b|القاهرة|الجيزة|الإسكندرية|الاسكندرية|'
                           r'السيسي|مدبولي|الأزهر|الجنيه المصري|البورصة المصرية|محافظات مصر|وزير التعليم|'
                           r'وزير الصحة|الداخلية المصرية|\bقنا\b|أسيوط|المنصورة|طنطا|الفيوم|بنى سويف|سوهاج|'
                           r'الأقصر|أسوان|بورسعيد|السويس|دمياط|الشرقية|الدقهلية|المنوفية|كفر الشيخ|البحيرة|'
                           r'شبين الكوم|مدينة نصر|المعادي|التجمع الخامس|العاصمة الإدارية|النيل\b)')
        _FOREIGN = {
            'روسيا': r'(روسيا|موسكو|بوتين|أوكرانيا|كييف|زيلينسكي)',
            'غزة': r'(غزة|إسرائيل|فلسطين|حماس|نتنياهو|الضفة|رفح)',
            'لبنان': r'(لبنان|بيروت|حزب الله)',
            'إيران': r'(إيران|الإيرانية|إيراني|الإيراني|طهران|هرمز|فارس)',
            'أمريكا': r'(أمريكا|واشنطن|ترامب|البيت الأبيض)',
            'الصين': r'(الصين|بكين|تايوان)',
            'تركيا': r'(تركيا|أنقرة)',
            'السودان': r'(السودان|الخرطوم)',
            'اليمن': r'(اليمن|صنعاء|الحوثي)',
            'سوريا': r'(سوريا|دمشق)',
            'الخليج': r'(الكويت|الكويتي|الأردن|الأردني|العراق|العراقي|الإمارات|الإماراتي|قطر|القطري|السعودية|السعودي|البحرين|عُمان|عمان|مسقط)',
            'المغرب العربي': r'(ليبيا|الليبي|تونس|التونسي|الجزائر|الجزائري|المغرب|المغربي|الرباط|نواكشوط)',
            'أفريقيا': r'(إثيوبيا|السودان|الخرطوم|تشاد|النيجر|الصومال|جيبوتي|إريتريا)',
        }
        _moved = 0
        _dropped_comp = 0
        _keep = []
        for _it in items:
            _t = (_it.get('title') or '')
            # (١/١ — طلب الأب) القاعدة على العنوان بس: الحدث الأساسي هو اللي في العنوان.
            # قبل كده كنا بنفحص التفاصيل كمان، فأي خبر عالمي بيذكر «مصر» في متنه كان بيعدّي.
            _txt = _t
            # (٢/١ — قرار الأب: تصنيف صح للخبر المصري) بند من مصدر مصري داخلي ميتنقلش
            # لـ«عالم» إلا لو عنوانه بيسمّي بلد أجنبي صريح. قبل كده كان أي عنوان من غير
            # كلمة «مصر» بيتنقل، فحوادث المحافظات كانت بتسيب تاب مصر.
            _foreign_hit = any(re.search(rx, _txt) for rx in _FOREIGN.values())
            _egy_src = (_it.get('source') or '').strip() in EGYPT_OUTLETS
            if _it.get('tab') == 'egypt' and not _EG.search(_txt) and (_foreign_hit or not _egy_src):
                _it['tab'] = 'world'
                _moved += 1
            _keep.append(_it)
        items = _keep
        if _moved or _dropped_comp:
            print("TABS: نقلت %d بند من مصر لعالم · شلت %d بند مركب" % (_moved, _dropped_comp), file=sys.stderr)
    except Exception as _e:
        print("tab fix skip %s" % str(_e)[:60], file=sys.stderr)

    # (٢/١ — عيب ظاهر في اللايف) شريط «عاجل» كان بيكتب «تاب مصر» على خبر إيراني، لأن تاب البند
    # بيتغير من مصر لعالم بعد ما الشريط اتحسب. هنا بنعيد حساب تاب الشريط من البنود النهائية.
    try:
        _brk = payload.get("breaking") or []
        for _b in _brk:
            _u = (_b.get("url") or "").split("#")[0]
            _tabs = []
            for _i in items:
                if ((_i.get("url") or "").split("#")[0] == _u) or _brk_same(_b.get("title") or "", _i.get("title") or ""):
                    _t = _i.get("tab")
                    if _t and _t not in _tabs:
                        _tabs.append(_t)
            if not _tabs:
                try:
                    _t = _cl.classify({"title": _b.get("title") or "", "summary": _b.get("summary") or "",
                                       "details": "", "source": _b.get("source") or ""})
                    if _t:
                        _tabs = [_t]
                except Exception:
                    pass
            if _tabs:
                _b["tabs"] = _tabs
                _b["tab"] = _tabs[0]
        print("BRK TABS: اتظبط تاب %d بند عاجل" % len(_brk), file=sys.stderr)
    except Exception as _e:
        print("BRK TABS fail %s" % str(_e)[:60], file=sys.stderr)

    # (١/١ — طلب الأب) الحدث الكبير ميتزحزش بالحصص: أي بند تصنيفه «عاجل» في آخر ٢٤ ساعة
    # وطلع من التطبيق لأن الفيدات دارت — بيرجع أول تابـه من الأرشيف.
    try:
        import notify_policy as _NPp
        _arch = (json.load(open(os.path.join(HERE, "archive.json"), encoding="utf-8")) or {}).get("items") or []
        _have_u = {(i.get("url") or "").split("#")[0] for i in items}
        _pin = []
        for _a in _arch:
            _u = (_a.get("url") or "").split("#")[0]
            if not _u or _u in _have_u:
                continue
            try:
                _p = datetime.datetime.fromisoformat(_a.get("published") or "")
                if _p.tzinfo is None:
                    _p = _p.replace(tzinfo=CAIRO)
            except Exception:
                continue
            if (NOW - _p).total_seconds() / 3600.0 > 24:
                continue
            if _NPp.urgency(_a.get("title") or "") != "urgent":
                continue
            _pin.append(_a)
        if _pin:
            _pin.sort(key=lambda x: (x.get("published") or ""), reverse=True)
            _pin = _pin[:10]
            items = _pin + items
            print("PIN: رجّعت %d بند حدث كبير من الأرشيف (%s)" % (
                len(_pin), " · ".join((x.get("title") or "")[:28] for x in _pin)), file=sys.stderr)
    except Exception as _ep:
        print("pin skip %s" % str(_ep)[:60], file=sys.stderr)
    print("explain: real %d | filled %d | fallback numbers %d · timeout3h %d · floor %d · reinject %d | deferred %d | published %d" % (
        _explain_stats["real"], _explain_stats["filled"], _explain_stats["numbers"], _explain_stats["timeout"],
        _explain_stats["floor"], _explain_stats["reinject"], _explain_stats["deferred"], len(items)), file=sys.stderr)
    # (٣١/١٢) ممنوع ننشر بند من غير «نفهم إيه» أو بجملة مقطوعة من أولها — كان بيطلع كارت
    # وإشعار بيبدأوا في نص الكلام («6.1 درجات … USGS).»).
    # (٣١/١٢) نضمن إن اللي بيتكتب هو نفس اللي اتصلّح (الـgate بيبدّل items بقايمة جديدة)
    payload["items"] = items
    # (٣١/١٢ — طلب الأب) أي تاب من السبعة بينزل لصفر: بندمج بنود النسخة السابقة لنفس التاب
    try:
        _cnt = {}
        for _i in items:
            _cnt[_i.get("tab")] = _cnt.get(_i.get("tab"), 0) + 1
        _empty = [t for t in ("egypt", "world", "sport", "markets", "stocks", "weather", "global")
                  if not _cnt.get(t)]
        if _empty:
            _prevp = json.load(open(os.path.join(HERE, "news.json"), encoding="utf-8"))
            _urls = {(i.get("url") or "").split("#")[0] for i in items}
            _added = {}
            for _p in (_prevp.get("items") or []):
                _t = _p.get("tab")
                if _t not in _empty:
                    continue
                _u = (_p.get("url") or "").split("#")[0]
                if _u in _urls:
                    continue
                items.append(_p)
                _urls.add(_u)
                _added[_t] = _added.get(_t, 0) + 1
            payload["items"] = items
            print("TAB MERGE: %s → %s" % (_empty, _added), file=sys.stderr)
    except Exception as _e:
        print("TAB MERGE skip", _e, file=sys.stderr)
    _fx = ensure_explains(payload)
    if _fx:
        print("explain fixed (frag/empty)", _fx, file=sys.stderr)
    _np = os.path.join(HERE, "news.json")
    try:
        if os.path.exists(_np):
            import shutil as _sh
            _sh.copyfile(_np, os.path.join(HERE, ".news_prev.json"))
    except Exception:
        pass
    json.dump(payload, open(_np, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # (٣١/١٢) التفاصيل لازم تتولد هنا كمان: الوركفلوه بيدفع news.json من غير ما يشغّل publish_all،
    # فكان كل run بيرجّع التفاصيل لصفر ويمسح شغلنا.
    try:
        import subprocess as _sp
        _sp.run([sys.executable, os.path.join(HERE, 'details.py')], timeout=240,
                env=dict(os.environ, DETAILS_BUDGET='200', DETAILS_MAX='120'),
                stdout=_sp.DEVNULL, stderr=_sp.DEVNULL)
        payload = json.load(open(os.path.join(HERE, "news.json"), encoding="utf-8"))
        items = payload.get("items", items)
        print("details in update: %d/%d" % (sum(1 for i in items if i.get("details")), len(items)), file=sys.stderr)
    except Exception as e:
        print("details in update skip", e, file=sys.stderr)
    # (٣١/١٢ — طلب الأب) كل بوابات النشر بتشتغل هنا جوه update.py، قبل أي push:
    # تنضيف النص → تكرار التفاصيل/الشرح → التكرار بين الصفحات → التصنيف → العاجل ٦ ساعات → الحد الأدنى.
    _gate_block = final_gates()
    if _gate_block:
        print("GATES BLOCKED — مش بننشر النسخة دي: %s" % _gate_block, file=sys.stderr)
        try:
            import shutil as _sh2
            _prev = os.path.join(HERE, ".news_prev.json")
            if os.path.exists(_prev):
                _sh2.copyfile(_prev, _np)
                print("GATES: رجّعت النسخة السابقة من news.json", file=sys.stderr)
        except Exception as _e:
            print("GATES restore fail", _e, file=sys.stderr)
        sys.exit(0)
    # (٢/١ — قرارات الأب) ضبط الفيد النهائي: حد أدنى ٥ لكل تاب · سقف ٥ لكل قصة ·
    # الأسواق آخر إغلاق · طقس يومي · تصنيف مصر — قبل أي push أو تشفير.
    try:
        import final_fix as _ff
        _ff.run()
        payload = json.load(open(os.path.join(HERE, "news.json"), encoding="utf-8"))
        items = payload.get("items", items)
    except Exception as _e:
        print("final_fix skip %s" % str(_e)[:80], file=sys.stderr)
    try:
        import subprocess
        subprocess.run([sys.executable, os.path.join(HERE, "img_fill.py")], timeout=90,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        payload = json.load(open(os.path.join(HERE, "news.json"), encoding="utf-8"))
        items = payload.get("items", items)
    except Exception as e:
        print("img_fill skip", e, file=sys.stderr)
    arch_n = update_archive(items)
    try:
        update_week_pool(items)
    except Exception as e:
        print("week pool skip", e, file=sys.stderr)
    hl_n = update_highlights()
    # دفع فوري بعد النشر (قرار ٢٨/١٢ ٢:٠١ص): الفجوة بين الإصدار والإشعار تبقى ثواني مش ١٠ دقايق.
    # في Actions مفيش مفاتيح VAPID (في الڤولت بالساندبوكس) → skipped:no_keys، والوايك بيمسكها.
    _pp = "skipped:no_keys"
    try:
        if os.path.exists("/home/sandbox/.vault/vapid-nabd/private.pem"):
            import subprocess as _sp2
            _r = _sp2.run([sys.executable, os.path.join(HERE, "push_send.py"), "--breaking"],
                          timeout=100, capture_output=True, text=True)
            _pp = "ok" if _r.returncode == 0 else ("failed:rc=%d" % _r.returncode)
            _tail = [l for l in (_r.stdout or "").strip().split("\n") if l.startswith("AUDIT")]
            if _tail:
                print("post_publish_push AUDIT:", _tail[-1], file=sys.stderr)
        else:
            _pp = "skipped:no_keys"
    except Exception as _e:
        _pp = "failed:%s" % str(_e)[:40]
    try:
        payload = json.load(open(os.path.join(HERE, "news.json"), encoding="utf-8"))
        payload["post_publish_push"] = _pp
        _fx2 = ensure_explains(payload)
        if _fx2:
            print("explain fixed (final write)", _fx2, file=sys.stderr)
        json.dump(payload, open(os.path.join(HERE, "news.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    except Exception as _e:
        print("post_publish_push write skip", _e, file=sys.stderr)
    print("post_publish_push: %s" % _pp, file=sys.stderr)
    # (٣١/١٢) إشعارات المهم + تنبيه الماتشات قبلها (مواصفات إيهاب ٣:٢٢ص)
    try:
        if os.path.exists("/home/sandbox/.vault/vapid-nabd/private.pem"):
            import subprocess as _sp3
            _nh = _sp3.run([sys.executable, os.path.join(HERE, "notify_hub.py")],
                           timeout=60, capture_output=True, text=True)
            for _l in (_nh.stdout or "").strip().split("\n")[-4:]:
                if _l:
                    print("notify_hub:", _l, file=sys.stderr)
    except Exception as _e:
        print("notify_hub skip", str(_e)[:60], file=sys.stderr)
    print("items", len(items), {t: sum(1 for i in items if i["tab"] == t) for t in ("egypt", "world", "sport", "markets", "stocks")},
          "| sources", len({i["source"] for i in items}), "| breaking", len(breaking), "| archive", arch_n, "| highlights", hl_n, "| digest", dg_n)


if __name__ == "__main__":
    main()
