# -*- coding: utf-8 -*-
"""(٢/١ — قرارات الأب) ضبط الفيد النهائي قبل النشر:
١) كل تاب ≥ ٥ عناصر — لو مفيش جديد، القديم من النسخة المنشورة يفضل مكانه.
٢) قصة واحدة ≤ ٥ عناصر في الفيد (بدل ما خبر إيران/إسرائيل ياخد ٢١ من ٤٢).
٣) تاب الأسواق مايبقاش صفر: آخر إغلاق يفضل ظاهر من numbers.json.
٤) تاب الطقس: عنصر يومي متجدد من weather.json (open-meteo) لو أقدم عنصر عدّى ١٢ ساعة.
٥) تصنيف مصر: أي خبر مصري يفضل في تاب مصر حتى لو موضوعه خارجي.
"""
import json, os, re, sys, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
CAIRO = datetime.timezone(datetime.timedelta(hours=2))
MIN_PER_TAB = 5
MAX_PER_STORY = 5
TABS = ("egypt", "global", "sport", "markets", "stocks", "weather", "world")

STOP = set("""من في على عن الى إلى مع هذا هذه ذلك التي الذي اللي كان كانت هو هي ما لا لم لن قد كل بعض بين بعد قبل
كما ان أن او أو ثم حتى لكن عند لدى حول خلال ضمن دون ضد منذ الي الآن الان اليوم امس أمس غدا غدًا""".split())

EGY_HINT = re.compile(r"مصر|مصري|مصرية|القاهرة|الجيزة|الإسكندرية|اسكندرية|وزارة الداخلية|مجلس النواب|الحكومة المصرية|محافظات مصر|محافظ مصري|الجيش المصري|الأزهر|البابا تواضروس")


def norm(t):
    t = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", t or "")
    t = re.sub(r"[^\w\s\u0600-\u06FF]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def toks(t):
    return {w for w in norm(t).split() if len(w) > 2 and w not in STOP}


def iso(dt):
    return dt.astimezone(CAIRO).replace(microsecond=0).isoformat()


def load(name):
    try:
        return json.load(open(os.path.join(HERE, name), encoding="utf-8"))
    except Exception:
        return None


def prev_items():
    """النسخة المنشورة قبل كده — عشان نرجّع القديم بدل ما التاب يفضى."""
    out = []
    for f in (".news_prev.json", "news_prev_repo.json", "archive.json"):
        d = load(f)
        if d and d.get("items"):
            out.extend(d["items"])
    return out


def cluster_key(title):
    return frozenset(list(toks(title))[:8])


def story_clusters(items):
    """تجميع البنود اللي بتتكلم عن نفس القصة (تشابه كلمات العنوان)."""
    groups = []
    for it in items:
        t = toks(it.get("title") or "")
        placed = False
        for g in groups:
            inter = len(t & g["toks"])
            union = len(t | g["toks"]) or 1
            if inter >= 2 and inter / union >= 0.18:
                g["items"].append(it)
                g["toks"] |= t
                placed = True
                break
        if not placed:
            groups.append({"toks": set(t), "items": [it]})
    return groups


def cap_stories(items):
    keep = []
    for g in story_clusters(items):
        g["items"].sort(key=lambda x: x.get("published") or "", reverse=True)
        keep.extend(g["items"][:MAX_PER_STORY])
    # نرجع الترتيب الزمني الأصلي
    order = {id(i): n for n, i in enumerate(items)}
    keep.sort(key=lambda x: order.get(id(x), 0))
    return keep


def build_weather_item():
    w = load("weather.json") or {}
    places = w.get("places") or []
    if not places:
        return None
    pick = [p for p in places if p.get("name") in ("القاهرة", "الجيزة", "الإسكندرية", "أسيوط", "أسوان")] or places[:4]
    bits = ["%s %s°/%s°" % (p.get("name"), p.get("max"), p.get("min")) for p in pick]
    c = pick[0]
    now = datetime.datetime.now(CAIRO)
    title = "توقعات الطقس اليوم — %s %s° / %s°" % (c.get("name"), c.get("max"), c.get("min"))
    details = ("بيانات open-meteo.com لـ%s: " % now.strftime("%d/%m")) + " · ".join(bits) + \
              ". الأرقام دي العظمى/الصغرى المتوقعة خلال اليوم، مش درجة الحرارة دلوقتي."
    khulasa = "الحرارة العظمى النهاردة %s° والصغرى %s° في %s، و%s." % (
        c.get("max"), c.get("min"), c.get("name"), (c.get("cond") or "").strip() or "الجو مستقر")
    dalala = "الفرق بين العظمى والصغرى كبير، فالجو بيسخن نهارًا ويبرد بعد المغرب — خد بالك في المشاوير الصبح والليل."
    return {
        "tab": "weather", "title": title, "google": False,
        "summary": details, "khulasa": khulasa, "dalala": dalala, "pending_explain": False,
        "source": "open-meteo.com", "details": details,
        "image": "", "url": "https://open-meteo.com/",
        "published": iso(now), "breaking": False, "details_failed": "0",
        "auto": "weather_daily",
    }


def build_markets_item(group=("بورصة ونفط", "عملات")):
    n = load("numbers.json") or {}
    items = n.get("items") or []
    want = [i for i in items if i.get("group") in group and i.get("value")]
    if not want:
        return None
    pick = want[:6]
    now = datetime.datetime.now(CAIRO)
    bits = ["%s %s" % (p.get("label"), p.get("value")) for p in pick]
    details = "آخر أرقام متاحة (المصدر: %s): " % (pick[0].get("source") or "—") + " · ".join(bits) + \
              ". الأرقام دي آخر قيمة منشورة من المصدر، والسوق ممكن يكون قافل."
    khulasa = "آخر إغلاق مسجّل: %s." % " · ".join(bits[:3])
    dalala = "لما السوق يكون قافل الأرقام دي بتفضل مرجع لآخر جلسة، مش سعر لحظي."
    return {
        "tab": "markets", "title": "آخر إغلاق — %s %s" % (pick[0].get("label"), pick[0].get("value")),
        "google": False, "summary": details, "khulasa": khulasa, "dalala": dalala,
        "pending_explain": False, "source": pick[0].get("source") or "—", "details": details,
        "image": "", "url": "https://ehabammar56-arch.github.io/akhbar/#markets",
        "published": iso(now), "breaking": False, "details_failed": "0",
        "auto": "markets_close",
    }


def age_h(it):
    try:
        d = datetime.datetime.fromisoformat(it.get("published"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=CAIRO)
        return (datetime.datetime.now(CAIRO) - d.astimezone(CAIRO)).total_seconds() / 3600.0
    except Exception:
        return 999.0




EGY_SOURCES = {"الشروق", "المصري اليوم", "صدى البلد", "فيتو", "مصراوي", "القاهرة 24", "مدى مصر",
               "اليوم السابع", "الأهرام", "البوابة نيوز", "جريدة المال", "مباشر", "بنكي", "حابي",
               "أموال الغد", "الوطن", "دار الهلال", "سي نيوز", "المال", "الأخبار المسائى",
               "الوطنية للصحافة", "الشروق — حوادث", "مصر 24"}


def pull_egypt_back(items):
    """(٢/١ — قرار الأب) تاب مصر ما يبقاش أقدم من ٣ ساعات بالليل: بنرجّع أحدث بنود
    المصادر المصرية اللي اتصنّفت «عالم» لتاب مصر (نقل، مش تكرار)."""
    eg = [i for i in items if i.get("tab") == "egypt"]
    newest = max([i.get("published") or "" for i in eg], default="")
    if newest:
        try:
            d = datetime.datetime.fromisoformat(newest)
            if d.tzinfo is None:
                d = d.replace(tzinfo=CAIRO)
            if (datetime.datetime.now(CAIRO) - d.astimezone(CAIRO)).total_seconds() < 3 * 3600:
                return items, 0
        except Exception:
            pass
    # (٢/١) بنرجّع بس اللي عنوانه فيه زاوية مصرية — خبر الكويت من مصدر مصري مش خبر مصري
    cands = [i for i in items if i.get("tab") in ("world", "global")
             and EGY_HINT.search(i.get("title") or "")]
    cands.sort(key=lambda x: x.get("published") or "", reverse=True)
    moved = 0
    for c in cands:
        c["tab"] = "egypt"
        moved += 1
        try:
            d = datetime.datetime.fromisoformat(c.get("published") or "")
            if d.tzinfo is None:
                d = d.replace(tzinfo=CAIRO)
            if (datetime.datetime.now(CAIRO) - d.astimezone(CAIRO)).total_seconds() < 3 * 3600:
                break
        except Exception:
            break
    return items, moved


FILLER = re.compile(r"أبراج|الأبراج|حظك|برج (?:الحمل|الثور|الجوزاء|السرطان|الأسد|العذراء|الميزان|العقرب|القوس|الجدي|الدلو|الحوت)|هل تعلم|منوعات|فنانات|فنانين|مشاهير|مسلسلات|أفلام|أغنية جديدة|مهرجان")

# (٢/١) بند ميرجعش لتاب رياضة من غير كلمة رياضية في عنوانه — كان خبر إيراني اتشال من عالم
# ورجع رياضة في التعبئة القديمة.
SPORT_OK = re.compile(r"رياض|مباراة|مباريات|الدوري|لاعب|منتخب|كأس|هدف|أهداف|ملعب|الحكم|انتقال|صفقة|"
                      r"أولمبي|دوري أبطال|ميسي|رونالدو|صلاح|كرة|تنس|سباحة|ملاكمة|فيفا|كاف|يويفا|"
                      r"تشيلسي|ريال مدريد|برشلونة|ليفربول|مانشستر|يوفنتوس|إنتر|ميلان|بايرن|الهلال|"
                      r"النصر|الترجي|الوداد|الرجاء|السوبر|هدافين|بطولة|فريق|الأهلي|الزمالك|بيراميدز|"
                      r"المصري|إنبي|سموحة|الإسماعيلي|الجونة|بتروجت|الأولمبياد|ماراثون|سباق")


def drop_filler(items):
    out = [i for i in items if not (FILLER.search(i.get("title") or "") and i.get("tab") != "weather")]
    return out, len(items) - len(out)


def fix(items, prev):
    # ٠) حشو ممنوع في أي تاب (أبراج/حظك/هل تعلم/منوعات)
    items, _filler = drop_filler(items)
    # ٥) تصنيف مصر
    moved = 0
    for it in items:
        if it.get("tab") in ("egypt", "stocks") and EGY_HINT.search((it.get("title") or "") + " " + (it.get("summary") or "")):
            if it.get("tab") != "egypt" and EGY_HINT.search(it.get("title") or ""):
                it["tab"] = "egypt"
                moved += 1
    # ٥ب) بوابة نهائية: بند في مصر عنوانه لبلد أجنبي ومفيهوش أي زاوية مصرية → عالم
    FOREIGN = re.compile(r"(إيران|الإيرانية|إيراني|الإيراني|طهران|هرمز|فارس|إسرائيل|الإسرائيلي|غزة|"
                         r"لبنان|سوريا|العراق|العراقي|الكويت|الكويتي|الأردن|الأردني|الإمارات|قطر|"
                         r"السعودية|السعودي|البحرين|عُمان|اليمن|الحوثي|تركيا|التركي|أمريكا|الأمريكي|"
                         r"ترامب|روسيا|أوكرانيا|الصين|تايوان|ليبيا|تونس|الجزائر|المغرب|السودان|"
                         r"الخرطوم|إثيوبيا|الصومال|باكستان|أفغانستان|نيجيريا|مالي|تشاد)")
    _moved_foreign = 0
    for it in items:
        if it.get("tab") == "egypt":
            _t = it.get("title") or ""
            if FOREIGN.search(_t) and not EGY_HINT.search(_t):
                it["tab"] = "world"
                _moved_foreign += 1
    # ٢) سقف القصة
    before = len(items)
    items = cap_stories(items)
    capped = before - len(items)
    # ٤) الطقس: نشيل أي بند أقدم من ٣٦ ساعة ونحط بدله عنصر اليوم
    items = [i for i in items if not (i.get("tab") == "weather" and age_h(i) > 36)]
    wth = [i for i in items if i.get("tab") == "weather"]
    if not wth or age_h(max(wth, key=lambda x: x.get("published") or "")) > 12:
        w = build_weather_item()
        if w:
            items = [i for i in items if i.get("tab") != "weather" or age_h(i) <= 12] + [w]
    # ٣) الأسواق آخر إغلاق
    mk = [i for i in items if i.get("tab") == "markets"]
    if len(mk) < MIN_PER_TAB or (mk and age_h(max(mk, key=lambda x: x.get("published") or "")) > 6):
        m = build_markets_item()
        if m:
            items.append(m)
    # ١) حد أدنى ٥ لكل تاب من النسخة المنشورة
    have = {t: [i for i in items if i.get("tab") == t] for t in TABS}
    urls = {(i.get("url") or "").split("#")[0] for i in items}
    titles = [i.get("title") or "" for i in items]
    added = {}
    for t in TABS:
        need = MIN_PER_TAB - len(have[t])
        if need <= 0:
            continue
        pool = [p for p in prev if p.get("tab") == t]
        pool.sort(key=lambda x: x.get("published") or "", reverse=True)
        n = 0
        for p in pool:
            u = (p.get("url") or "").split("#")[0]
            if u and u in urls:
                continue
            if (p.get("title") or "") in titles:
                continue
            items.append(p)
            if u:
                urls.add(u)
            titles.append(p.get("title") or "")
            n += 1
            if n >= need:
                break
        added[t] = n
    # ٦ب) البورصة: لو لسه أقل من ٥ بعد التعبئة، بنضيف «آخر إغلاق» من numbers.json
    if sum(1 for i in items if i.get("tab") == "stocks") < MIN_PER_TAB:
        m = build_markets_item(("بورصة ونفط",))
        if m:
            m["tab"] = "stocks"
            m["title"] = "آخر إغلاق للبورصة — " + (m.get("title") or "").replace("آخر إغلاق — ", "")
            items.append(m)
    # ٦) مصر: نرجّع أحدث بنود المصادر المصرية من «عالم» لو التاب أقدم من ٣ ساعات
    items, pulled = pull_egypt_back(items)
    # (٢/١ — تقرير الأب ١٠:٤٣) تاب ما ينزلش عن حجمه القديم ولا يرجع لساعات قديمة بسبب بند
    # واحد اتشال من بوابة جودة: بنكمّل كل تاب من النسخة المنشورة قبل كده (بنود حقيقية
    # سبق نشرها، مش حشو) لحد عدد التاب القديم، وبنجيب أحدث بند لو الجديد بقى أقدم منه.
    _restored = {}
    _prevpub = (load(".news_prev.json") or {}).get("items") or []
    for t in TABS:
        cur = [i for i in items if i.get("tab") == t]
        old = [p for p in _prevpub if p.get("tab") == t and not FILLER.search(p.get("title") or "")]
        if t == "sport":
            old = [p for p in old if SPORT_OK.search(p.get("title") or "")]
        if not old:
            continue
        need = len(old) - len(cur)
        _cnew = max([i.get("published") or "" for i in cur] or [""])
        _onew = max([p.get("published") or "" for p in old] or [""])
        if need <= 0 and _onew <= _cnew:
            continue
        need = max(1, min(need, 10))
        old.sort(key=lambda x: x.get("published") or "", reverse=True)
        n = 0
        for p in old:
            u = (p.get("url") or "").split("#")[0]
            if u and u in urls:
                continue
            if (p.get("title") or "") in titles:
                continue
            items.append(p)
            if u:
                urls.add(u)
            titles.append(p.get("title") or "")
            n += 1
            if n >= need:
                break
        if n:
            _restored[t] = n
    if _restored:
        print("final_fix restore: %s" % _restored, file=sys.stderr)
    # ترتيب: الأحدث الأول
    items.sort(key=lambda x: x.get("published") or "", reverse=True)
    return items, {"filler": _filler, "moved_egypt": moved, "story_capped": capped, "filled": added,
                   "egypt_pulled": pulled, "foreign_out": _moved_foreign, "restored": _restored}


def run():
    d = load("news.json")
    if not d:
        print("final_fix: مفيش news.json", file=sys.stderr)
        return 1
    items = d.get("items") or []
    prev = prev_items()
    items, info = fix(items, prev)
    d["items"] = items
    counts = {t: sum(1 for i in items if i.get("tab") == t) for t in TABS}
    newest = {}
    for t in TABS:
        vs = [i.get("published") for i in items if i.get("tab") == t]
        newest[t] = max(vs) if vs else "-"
    d["tab_counts"] = counts
    json.dump(d, open(os.path.join(HERE, "news.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("final_fix: %d بند · القصة اتقصت %d · مصر اتنقلت %d · تعبئة %s" % (
        len(items), info["story_capped"], info["moved_egypt"], info["filled"]), file=sys.stderr)
    print("final_fix tabs: " + " · ".join("%s %d (%s)" % (t, counts[t], newest[t]) for t in TABS), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(run())
