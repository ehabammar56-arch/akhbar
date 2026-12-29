# -*- coding: utf-8 -*-
"""تصنيف صريح لكروت الأخبار على التابات + منع تكرار نفس الواقعة بين تابين.

قواعد صريحة (كلمات مفتاحية لكل تاب)، وبتشتغل على news.json و archive.json.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))

def _rx(words):
    return re.compile('|'.join(r'(?<!\w)%s(?!\w)' % re.escape(w) for w in words))

WEATHER = _rx(['الطقس', 'الأرصاد', 'حالة الجو', 'الحرارة', 'أمطار', 'رياح', 'موجة حارة', 'موجة برد', 'شبورة', 'الصقيع', 'درجات الحرارة'])
SPORT = _rx(['مباراة', 'مباريات', 'ماتش', 'الدوري', 'دوري', 'هدف', 'أهداف', 'هاتريك', 'هداف', 'لاعب', 'لاعبين',
             'مدرب', 'ملعب', 'كأس', 'بطولة', 'بطولات', 'تصفيات', 'أولمبياد', 'مونديال', 'انتقالات',
             'الأهلي', 'الزمالك', 'بيراميدز', 'إنبي', 'الإسماعيلي', 'سموحة', 'المصري البورسعيدي', 'زد', 'فاركو',
             'ليفربول', 'ريال مدريد', 'برشلونة', 'مانشستر', 'يوفنتوس', 'إنتر', 'ميلان', 'بايرن', 'دورتموند',
             'أرسنال', 'تشيلسي', 'توتنهام', 'صلاح', 'رونالدو', 'ميسي', 'الكاف', 'فيفا', 'اتحاد الكرة',
             'كرة القدم', 'كرة السلة', 'كرة اليد', 'الكرة الطائرة', 'تنس', 'ملاكمة', 'سباحة', 'بريميرليج', 'أبطال أفريقيا'])
STOCKS = _rx(['البورصة المصرية', 'EGX', 'إيجي إكس', 'رأس المال السوقي', 'التداول', 'تداولات', 'الأسهم', 'أسهم',
              'الاكتتاب', 'المؤشر الرئيسي', 'السوق المصري', 'البورصة'])
# مطابقة بالجذر (مش بكلمة كاملة) عشان «المؤشرات» و«والبورصة» و«بالأسهم» تتلقط
EG_STOCK_SUB = re.compile('|'.join(['البورصة المصرية', 'مؤشرات البورصة', 'مؤشر البورصة', 'مؤشرات السوق',
                                     'المؤشر الرئيسي', 'أسهم مصر', 'EGX', 'إيجي إكس']))
STOCK_SUB = re.compile('|'.join(['بورصة', 'EGX', 'إيجي إكس', 'التداول', 'تداولات', 'الأسهم', 'أسهم',
                                 'الاكتتاب', 'رأس المال السوقي', 'جلسة تداول',
                                 'المؤشر الرئيسي', 'مؤشرات البورصة', 'مؤشرات السوق', 'مؤشر البورصة']))
MONEY = _rx(['الدولار', 'الجنيه', 'اليورو', 'الريال', 'الدرهم', 'الدينار', 'الين', 'الذهب', 'الفضة', 'الأونصة',
             'النفط', 'برنت', 'الغاز', 'أسعار', 'سعر', 'وديعة', 'الودائع', 'الفائدة', 'التضخم', 'البنوك', 'بنك',
             'العملة', 'العملات', 'السلع', 'المعادن', 'السندات', 'صندوق النقد', 'الخزانة الأمريكية', 'العقوبات',
             'عيار', 'مصنعية', 'الاستثمار', 'الموازنة', 'الدين العام', 'الناتج المحلي'])
EGY = _rx(['مصر', 'مصري', 'مصرية', 'المصرية', 'المصري', 'المصريين', 'القاهرة', 'الإسكندرية', 'الجيزة', 'المنوفية', 'سيناء', 'العريش', 'الوراق',
           'الأزهر', 'الكنيسة', 'النيابة', 'الداخلية', 'التموين', 'الإسكان'])
EGY_DOMESTIC = _rx(['رئيس الوزراء', 'مجلس النواب', 'مجلس الوزراء', 'الحكومة', 'وزير', 'وزارة', 'محافظ', 'جامعة',
                    'مدرسة', 'المواطن', 'المواطنين', 'مدبولي', 'السيسي'])
WORLD = _rx(['إيران', 'إيراني', 'إسرائيل', 'الإسرائيلي', 'الاحتلال', 'غزة', 'فلسطين', 'أوكرانيا', 'روسيا', 'روسي',
             'أمريكا', 'الأمريكي', 'ترامب', 'سوريا', 'لبنان', 'بيروت', 'حزب الله', 'السودان', 'تركيا', 'الصين',
             'الصيني', 'أوروبا', 'الأوروبي', 'بريطانيا', 'فرنسا', 'ألمانيا', 'الهند', 'باكستان', 'العراق', 'اليمن',
             'ليبيا', 'تونس', 'الجزائر', 'المغرب', 'الكويت', 'السعودية', 'الإمارات', 'قطر', 'الأردن', 'البحرين',
             'الناتو', 'بوتين', 'زيلينسكي', 'نتانياهو', 'آيزنكوت', 'بزشكيان', 'إثيوبيا', 'سد النهضة', 'الكونغو',
             'نيجيريا', 'كينيا', 'أفريقيا', 'اليابان', 'كوريا', 'فنزويلا', 'كندا', 'إسبانيا', 'إيطاليا', 'هولندا',
             'الأردني', 'الأردنية'])
GLOBAL_MKT = _rx(['البورصة العالمية', 'وول ستريت', 'ناسداك', 'داو جونز', 'الفيدرالي', 'الأسواق العالمية', 'السلع العالمية',
                  'البورصة الأمريكية', 'البورصة اليابانية', 'بورصة لندن', 'بورصة هونج كونج', 'البورصات الآسيوية',
                  'البورصات الأوروبية', 'نيكاي', 'ستاندرد آند بورز', 'الأسهم الأمريكية', 'الأسهم الأوروبية'])
# (٢٩/١٢ — ملاحظة الأب) أخبار البورصة الأمريكية/وول ستريت/الفائدة الأمريكية مكانها «البورصة العالمية»،
# إلا لو فيه سياق مصري أو سلعي (ذهب/نفط/عملات) — ساعتها تفضل «أسواق» زي الأول.
US_MKT = _rx(['وول ستريت', 'ناسداك', 'داو جونز', 'ستاندرد آند بورز', 'البورصة الأمريكية', 'الأسهم الأمريكية',
              'الفائدة الأمريكية', 'الفيدرالي', 'الاحتياطي الفيدرالي', 'وول ستريت جورنال',
              'البنك المركزي الأمريكي', 'المركزي الأمريكي'])
COMMOD = _rx(['الذهب', 'الفضة', 'الأونصة', 'النفط', 'برنت', 'الغاز', 'السلع', 'القمح', 'النحاس', 'الحديد',
              'الدولار', 'اليورو', 'الين', 'الجنيه', 'العملات', 'العملة', 'المعادن'])
# «البنك المركزي» من غير «الأمريكي/الفيدرالي» جنبه = البنك المركزي المصري (سياق مصري)
EG_CB = re.compile(r'البنك المركزي(?!.{0,15}(الأمريكي|الفيدرالي))')
JUSTICE = _rx(['محاكمة', 'محكمة', 'المحكمة', 'إرهاب', 'النيابة العامة'])

def _t(it):
    return ((it.get('title') or '') + ' ' + (it.get('summary') or '') + ' ' + (it.get('khulasa') or '')).strip()

EG_STOCK = _rx(['البورصة المصرية', 'EGX', 'إيجي إكس', 'رأس المال السوقي', 'المؤشر الرئيسي', 'الاكتتاب',
                 'أسهم مصر', 'البورصة تربح', 'مؤشرات البورصة', 'مؤشر البورصة', 'مؤشرات السوق'])
MACRO_EG = _rx(['الموازنة', 'الدين العام', 'الناتج المحلي', 'صندوق النقد', 'الاقتصاد المصري', 'دين أجهزة الموازنة'])

def _decide(t):
    if WEATHER.search(t) and not SPORT.search(t):
        return 'weather'
    if SPORT.search(t):
        return 'sport'
    if JUSTICE.search(t) and not (GLOBAL_MKT.search(t) or WORLD.search(t)):
        return 'egypt'
    egy = bool(EGY.search(t)); dom = bool(EGY_DOMESTIC.search(t)); world = bool(WORLD.search(t))
    if STOCKS.search(t) or STOCK_SUB.search(t):
        # تاب «البورصة» للبورصة المصرية بس؛ أسهم بره مصر مكانها الأسواق العالمية
        strong_eg = bool(EG_STOCK.search(t) or EG_STOCK_SUB.search(t))
        if GLOBAL_MKT.search(t) and not strong_eg:
            return 'global'
        if JUSTICE.search(t) and not strong_eg:
            return 'egypt'
        if world and not strong_eg and not egy:
            return 'world'
        return 'stocks'
    if MACRO_EG.search(t):
        return 'egypt'
    if US_MKT.search(t) and not (EGY.search(t) or EG_CB.search(t) or EG_STOCK.search(t) or EG_STOCK_SUB.search(t) or COMMOD.search(t)):
        return 'global'
    if MONEY.search(t):
        if egy and dom:
            return 'egypt'
        return 'markets'
    if GLOBAL_MKT.search(t):
        return 'global'
    if dom and (egy or not world):
        return 'egypt'
    if world:
        return 'world'
    if egy:
        return 'egypt'
    return None

def classify(it):
    """العنوان الأول (أنضف)، والملخص بس لو العنوان مافيهوش إشارة."""
    for text in ((it.get('title') or ''), _t(it)):
        r = _decide(text)
        if r:
            return r
    return it.get('tab') or 'world'

AR_STOP = set('من في على إلى عن مع هذا هذه ذلك التي الذي كل بعد قبل بين عند خلال دون ضد منذ حتى أو و ثم لكن أن إن ما لا لم لن هو هي هم كان كانت يكون قد كما أيضا فقط غير سوى بعض أي'.split())
def _norm(s):
    s = re.sub(r'[أإآ]', 'ا', s or '').replace('ى', 'ي').replace('ة', 'ه')
    s = re.sub(r'[^\w\s]', ' ', s)
    return [w for w in s.split() if len(w) > 2 and w not in AR_STOP]

def similar(a, b):
    A, B = set(_norm(a)), set(_norm(b))
    if not A or not B: return 0.0
    return len(A & B) / max(1, min(len(A), len(B)))

PRIORITY = {'sport': 0, 'stocks': 1, 'markets': 2, 'egypt': 3, 'world': 4, 'global': 5, 'weather': 6}

def run(path, dry=False):
    d = json.load(open(path, encoding='utf-8'))
    items = d.get('items') or []
    moved = []
    for it in items:
        if it.get('lang') == 'en':
            continue
        old = it.get('tab'); new = classify(it)
        if new != old:
            moved.append((old, new, (it.get('title') or '')[:70]))
            if not dry: it['tab'] = new
    drop = []
    for i in range(len(items)):
        a = items[i]
        if not a.get('url'): continue
        for j in range(i + 1, len(items)):
            b = items[j]
            if not b.get('url') or a.get('tab') == b.get('tab'): continue
            if similar(_t(a), _t(b)) >= 0.72:
                loser = b if PRIORITY.get(a.get('tab'), 9) <= PRIORITY.get(b.get('tab'), 9) else a
                if loser not in drop: drop.append(loser)
    if not dry:
        keep = [x for x in items if x not in drop]
        if len(keep) != len(items): d['items'] = keep
        json.dump(d, open(path, 'w', encoding='utf-8'), ensure_ascii=False)
    return moved, drop, len(items)

if __name__ == '__main__':
    dry = '--dry' in sys.argv
    for name in ('news.json', 'archive.json'):
        p = os.path.join(HERE, name)
        if not os.path.exists(p): continue
        moved, drop, n = run(p, dry)
        print(name, 'items', n, 'moved', len(moved), 'dupes', len(drop))
        for old, new, title in moved:
            print('   %-7s -> %-7s  %s' % (old, new, title))
        for it in drop:
            print('   DUP from', it.get('tab'), '|', (it.get('title') or '')[:60])
