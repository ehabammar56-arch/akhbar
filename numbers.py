#!/usr/bin/env python3
"""Live numbers for the bottom ticker of نبض.

Rule: every item is a number the source publishes right now. Nothing is calculated
here. If a source does not publish a weight, a currency or an index, that item is
dropped instead of being estimated. Each item carries its source name and the time
the source says it was updated.
"""
import json, os, re, sys, datetime, zoneinfo, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
from concurrent.futures import ThreadPoolExecutor

CAIRO = zoneinfo.ZoneInfo("Africa/Cairo")
UA = {"User-Agent": "Mozilla/5.0 (compatible; Nabd/1.0)"}
MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو",
          "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


def get_json(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def get_html(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def text_of(h):
    t = re.sub(r"<script.*?</script>", "", h, flags=re.S)
    t = re.sub(r"<style.*?</style>", "", t, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))


def hhmm(dt=None):
    return (dt or datetime.datetime.now(CAIRO)).astimezone(CAIRO).strftime("%H:%M")


def day_at(dt):
    """Source update time: HH:MM when it is today, otherwise day/month HH:MM."""
    dt = dt.astimezone(CAIRO)
    if dt.date() == datetime.datetime.now(CAIRO).date():
        return dt.strftime("%H:%M")
    return "%d/%d %s" % (dt.day, dt.month, dt.strftime("%H:%M"))


def item(label, value, short, at, source, group, buy=None, sell=None, note=None, fact=None, kickoff=False):
    it = {"label": label, "short": short, "at": at, "time": "تحديث " + at,
          "source": source, "group": group}
    if buy is not None and sell is not None:
        # both prices come straight from the source; شراء = what the reader pays to buy,
        # بيع = what the reader gets when selling.
        it["buy"], it["sell"] = buy, sell
    else:
        it["value"] = value
    if note:
        it["note"] = note
    if fact:
        it["fact"] = fact
    if kickoff:
        it["kickoff"] = True
    return it


# «هل تعلم» — معلومة قصيرة صحيحة عن كل بند، بتظهر في الشيت تحت الأرقام.
FACTS = {
    "الدولار": "سعر البنك المركزي هو المرجع الرسمي لسعر الدولار، وسعر السوق الموازي بيكون مختلف عنه.",
    "اليورو": "اليورو هو العملة الرسمية لمنطقة اليورو في الاتحاد الأوروبي، وبيصدره البنك المركزي الأوروبي.",
    "الإسترليني": "الجنيه الإسترليني من أقدم العملات اللي لسه بتتداول في العالم، وبيصدره بنك إنجلترا.",
    "الريال السعودي": "الريال السعودي مربوط بالدولار بسعر ثابت، فبيتحرك مع الدولار مقابل الجنيه.",
    "الدرهم الإماراتي": "الدرهم الإماراتي مربوط بالدولار بسعر ثابت، وسياسة الفايدة في الإمارات بتتحرك مع الأمريكية.",
    "الدينار الكويتي": "الدينار الكويتي من أعلى العملات قيمة في العالم، والكويت بتربطه بسلة عملات مش بالدولار لوحده.",
    "الدينار البحريني": "الدينار البحريني مربوط بالدولار، والدول اللي بتربط عملتها بالدولار بتستورد معاه سياسة الفايدة الأمريكية.",
    "الريال العماني": "الريال العماني مربوط بالدولار، وهو من العملات القليلة اللي بتتقسم لـ1000 بيسة.",
    "الريال القطري": "الريال القطري مربوط بالدولار بسعر ثابت، واقتصاد قطر بيعتمد على الغاز الطبيعي المسال.",
    "الدينار الأردني": "الدينار الأردني مربوط بالدولار، والأردن بيعتمد على التحويلات والسياحة والمساعدات كمصادر عملة صعبة.",
    "الين الياباني": "الين من أكتر العملات تداولًا في العالم، واليابان دولة تصدير فسعر عملتها بيأثر على تنافسية صادراتها.",
    "الفرنك السويسري": "الفرنك السويسري بيتعامل كملاذ آمن وقت الاضطرابات، لأن سويسرا بلد مستقر سياسيًا واقتصاديًا.",
    "الليرة التركية": "تركيا من أكبر أسواق التصدير المصرية، والليرة التركية بتعاني من تضخم مرتفع بيضعف قيمتها.",
    "الجنيه السوداني": "السودان جار مصر من الجنوب، والجنيه السوداني فقد جزء كبير من قيمته بسبب الحرب والأزمة الاقتصادية.",
    "اليوان الصيني": "الصين من أكبر مصادر واردات مصر، واليوان عملة بتتحكم الصين في سعرها في حدود ضيقة.",
    "ذهب عيار 24": "عيار 24 هو الذهب الخالص تقريبًا، وعيار 21 نسبة الذهب فيه 87.5% والباقي نحاس وفضة.",
    "ذهب عيار 21": "نسبة الذهب الخالص في عيار 21 هي 87.5%، والباقي نحاس وفضة، وعيار 24 هو الخالص.",
    "ذهب عيار 18": "نسبة الذهب الخالص في عيار 18 هي 75%، والباقي معادن تانية بتدّي المشغولات صلابة أكبر.",
    "الجنيه الذهب": "الجنيه الذهب المصري وزنه 8 جرام من عيار 21، وبيتستخدم كادخار أكتر من زينة.",
    "الأونصة (عالمي)": "الأونصة = 31.1035 جرام، وهي الوحدة اللي بيتسعّر بيها الذهب عالميًا.",
    "الأونصة (مصر)": "الأونصة = 31.1035 جرام، والسعر المحلي بيزيد عن العالمي بسبب المصنعية والسوق المحلي.",
    "الفضة (أونصة عالمية)": "الفضة أرخص من الذهب بكتير، وبتتحرك معاه بس بتقلبات أكبر، وليها استخدام صناعي واسع.",
    "EGX30": "مؤشر EGX30 بيقيس أداء أكبر 30 شركة في البورصة المصرية من حيث رأس المال السوقي والسيولة.",
    "EGX70": "مؤشر EGX70 بيقيس أداء 70 شركة متوسطة الحجم في البورصة المصرية.",
    "EGX100": "مؤشر EGX100 بيضم 100 شركة، فبيغطي السوق أوسع من EGX30 وEGX70.",
    "EGX30 محدد": "النسخة المحددة (Capped) بتحط سقف لوزن أي شركة واحدة عشان شركة كبيرة ما تسيطرش على المؤشر.",
    "EGX33 الشريعة": "مؤشر EGX33 بيضم الأسهم المتوافقة مع ضوابط الشريعة الإسلامية، وبيستبعد البنوك التقليدية وبعض الأنشطة.",
    "برنت": "برنت خام من بحر الشمال، وهو المرجع العالمي لتسعير أكتر من ثلثي النفط، وأخف وأحلى من غرب تكساس.",
}
BAR_FACT = "سعر السبيكة بيزيد عن الجرام العادي لأن عليه مصنعية، وسعر إعادة بيعها بيكون أقل من سعر شرائها."
WEATHER_FACT = "«العليا/الدنيا» هي أعلى وأدنى حرارة متوقعة خلال اليوم، مش الحرارة دلوقتي."


STATE = "/tmp/nabd_num_fail.json"


def _state():
    try:
        return json.load(open(STATE))
    except Exception:
        return {}


def _mark(name, ok):
    st = _state()
    st[name] = 0 if ok else int(st.get(name, 0)) + 1
    try:
        json.dump(st, open(STATE, "w"))
    except Exception:
        pass
    if not ok and st[name] >= 2:
        print("ALERT source failing repeatedly: %s (%d in a row)" % (name, st[name]), file=sys.stderr)


# ---------------------------------------------------------------- currencies
# (arabic name, code, source) - masrawy publishes Egyptian bank prices for these.
MASRAWY_FX = [("الدولار", "USD"), ("اليورو", "EUR"), ("الإسترليني", "GBP"),
              ("الريال السعودي", "SAR"), ("الدرهم الإماراتي", "AED"),
              ("الدينار الكويتي", "KWD"), ("الدينار البحريني", "BHD"),
              ("الريال العماني", "OMR"), ("الريال القطري", "QAR"),
              ("الدينار الأردني", "JOD"), ("الين الياباني", "JPY"),
              ("الفرنك السويسري", "CHF")]
ERAPI_FX = [("الليرة التركية", "TRY"), ("الجنيه السوداني", "SDG"), ("اليوان الصيني", "CNY")]


def _bank_rows(t):
    rows = []
    for m in re.finditer(r"((?:البنك|بنك|مصرف)[^0-9]{2,45}?)\s+(\d{2}/\d{2}/\d{4}) - ([\d:]+ [صم])\s+([\d.]+)\s+([\d.]+)", t):
        rows.append({"bank": m.group(1).strip(), "bank_at": m.group(3),
                     "sell": float(m.group(4)), "buy": float(m.group(5))})
    return rows


def masrawy_currency(name, code):
    """Published bank prices for 1 <code> in EGP: the central bank row when it quotes the
    currency, else the national bank, else the first bank on the page."""
    h = get_html("https://www.masrawy.com/currency?currency=%s" % code.lower())
    t = text_of(h)
    m = re.search(r"سعر ([^0-9]{2,40}?)([\d.,]+) جنيه مصري", t)
    if not m or name not in m.group(1):
        raise ValueError("page is not about %s" % code)
    rows = _bank_rows(t)
    if not rows:
        raise ValueError("no bank rows for %s" % code)
    pick = None
    for r in rows:
        if "المركزي" in r["bank"]:
            pick = r
            break
    if pick is None:
        for r in rows:
            if "الأهلي المصري" in r["bank"]:
                pick = r
                break
    if pick is None:
        pick = rows[0]
    at = hhmm()
    mu = re.search(r"آخر تحديث لسعر[^0-9]{0,60}?(\d{1,2}):(\d{2})", t)
    if mu:
        at = "%02d:%s" % (int(mu.group(1)), mu.group(2))
    buy, sell = pick["buy"], pick["sell"]      # زي ما المصدر بينشرهم: شراء البنك أقل من بيعه
    if not (0.001 <= sell <= 5000 and 0.001 <= buy <= 5000):
        raise ValueError("implausible %s buy=%s sell=%s" % (code, buy, sell))
    dec = 3 if buy < 1 else 2
    fmt = "%." + str(dec) + "f"
    return item(name, None, "مصرواي", at, "masrawy.com/currency (%s/EGP)" % code, "عملات",
                buy=fmt % buy, sell=fmt % sell, note=pick["bank"] + " · " + pick["bank_at"],
                fact=FACTS.get(name))


def erapi_currency(name, code):
    """Published rate of 1 <code> in EGP straight from the rate table (no conversion)."""
    d = None
    last = None
    for _attempt in range(3):
        try:
            d = get_json("https://open.er-api.com/v6/latest/%s" % code, timeout=8)
            break
        except Exception as e:  # noqa: BLE001
            last = e
    if d is None:
        raise ValueError("er-api %s unreachable: %s" % (code, last))
    if d.get("result") != "success":
        raise ValueError("fx not ok")
    val = float(d["rates"]["EGP"])
    if not (0.01 <= val <= 2000):
        raise ValueError("implausible %s = %s" % (code, val))
    upd = datetime.datetime.fromtimestamp(d["time_last_update_unix"], CAIRO)
    # المصدر ده بيحدّث مرة كل 24 ساعة، فالوقت لازم يبان صريح ومكتوب إنه مرجع يومي مش لحظي
    _at = "%d/%d %s" % (upd.day, upd.month, upd.strftime("%H:%M"))
    return item(name, ("%.3f ج" if val < 1 else "%.2f ج") % val, "مرجع يومي", _at,
                "open.er-api.com (%s/EGP)" % code, "عملات",
                note="سعر مرجعي يومي — المصدر بيحدّث مرة كل 24 ساعة (آخر تحديث %s)" % _at,
                fact=FACTS.get(name))


def currencies():
    out, errors = [], []
    def one(pair):
        name, code = pair
        if (name, code) in MASRAWY_FX:
            try:
                return masrawy_currency(name, code)
            except Exception as e:
                errors.append("masrawy %s: %s" % (code, e))
        try:
            return erapi_currency(name, code)
        except Exception as e:
            errors.append("er-api %s: %s" % (code, e))
            return None
    with ThreadPoolExecutor(max_workers=6) as ex:
        for r in ex.map(one, MASRAWY_FX + ERAPI_FX):
            if r:
                out.append(r)
    # (١/١ — قرار الأب) رقم واحد لكل عملة: سعر البنك هو الظاهر، والمرجعي يتشال
    # لو الاتنين موجودين. المرجعي بيفضل بس لو مفيش سعر بنك.
    _by = {}
    for _it in out:
        _lab = _it.get('label')
        _ref = 'مرجعي' in (_it.get('note') or '')
        _prev = _by.get(_lab)
        if _prev is None:
            _by[_lab] = _it
        elif 'مرجعي' in (_prev.get('note') or '') and not _ref:
            _by[_lab] = _it
    out = list(_by.values())
    for e in errors:
        print("fail currency %s" % e, file=sys.stderr)
    if not out:
        raise ValueError("no currency at all")
    return out


# --------------------------------------------------------------------- gold
def masrawy_gold():
    """Egyptian gold table (karats, ounce, pound) with both published prices per row."""
    h = get_html("https://www.masrawy.com/gold")
    t = text_of(h)
    at = hhmm()
    mu = re.search(r"آخر تحديث لأسعار الذهب[^0-9]{0,40}(\d{1,2}):(\d{2})", t)
    if mu:
        at = "%02d:%s" % (int(mu.group(1)), mu.group(2))
    out = {}

    def row(label, pattern, key):
        m = re.search(pattern, t)
        if not m:
            return
        sell = int(float(m.group(1).replace(",", "")))   # shop sells -> reader buys
        buy = int(float(m.group(2).replace(",", "")))    # shop buys  -> reader sells
        if not (500 <= buy <= 3_000_000 and 500 <= sell <= 3_000_000):
            return
        out[key] = item(label, None, "مصرواي", at, "masrawy.com/gold", "ذهب وفضة",
                        buy="{:,}".format(sell), sell="{:,}".format(buy), fact=FACTS.get(label))

    for k in ("24", "21", "18"):
        row("ذهب عيار %s" % k, r"سعر الذهب عيار %s ([\d,.]+) ([\d,.]+)" % k, k)
    row("الجنيه الذهب", r"سعر الجنيه الذهب ([\d,.]+) ([\d,.]+)", "pound")
    row("الأونصة (مصر)", r"سعر الأونصة- الأوقية ([\d,.]+) ([\d,.]+)", "ounce")
    if "24" not in out:
        raise ValueError("no karat rows on masrawy")
    return out


SABAYEK = ("https://www.sabayekegypt.com/gold-bullion/"
           "%d8%b3%d8%a8%d8%a7%d8%a6%d9%83-%d8%a7%d9%84%d8%b0%d9%87%d8%a8-%d9%85%d9%86-%d8%b3%d8%a7%d9%85/")


def _wfmt(w):
    return ("%d" % w) if float(w) == int(w) else ("%.2f" % w).rstrip("0").rstrip(".")


def gold_bars():
    """Published 24k bar prices, weight by weight (Sabayek Egypt / Sam). Only the weights the source lists."""
    h = get_html(SABAYEK)
    t = text_of(h)
    at = hhmm()
    mu = re.search(r"آخر تحديث[^0-9]{0,40}(\d{1,2}):(\d{2})", t)
    if mu:
        at = "%02d:%s" % (int(mu.group(1)), mu.group(2))
    table = re.search(r"<table.*?</table>", h, flags=re.S)
    if not table:
        raise ValueError("no bar table")
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", table.group(0), flags=re.S)
    out, seen = [], set()
    for r in rows:
        cells = [re.sub(r"<[^>]+>", "", c).strip()
                 for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, flags=re.S)]
        if len(cells) < 2 or "جرام" not in cells[0]:
            continue
        mw = re.search(r"(\d+(?:\.\d+)?)", cells[0])
        mp = re.search(r"([\d,]+)", cells[1])
        if not mw or not mp:
            continue
        w = float(mw.group(1))
        price = int(mp.group(1).replace(",", ""))
        if w <= 0 or w > 300 or price < 500 or w in seen:
            continue
        seen.add(w)
        resale = None
        if len(cells) >= 3:
            mr = re.search(r"([\d,]+)", cells[2])
            if mr:
                resale = int(mr.group(1).replace(",", ""))
        bf = BAR_FACT
        if resale and 100 <= resale < price:
            out.append(item("سبيكة %s جم (24)" % _wfmt(w), None, "سبايك مصر", at,
                            "sabayekegypt.com (سام للمعادن النفيسة)", "ذهب وفضة",
                            buy="{:,}".format(price), sell="{:,}".format(resale), fact=bf))
        else:
            out.append(item("سبيكة %s جم (24)" % _wfmt(w), "{:,} ج".format(price), "سبايك مصر", at,
                            "sabayekegypt.com (سام للمعادن النفيسة)", "ذهب وفضة", fact=bf))
    if len(out) < 3:
        raise ValueError("parsed only %d bar rows" % len(out))
    return out


def metals_world():
    out = []
    stamp = hhmm()
    g = get_json("https://api.gold-api.com/price/XAU")
    out.append(item("الأونصة (عالمي)", "${:,.0f}".format(float(g["price"])), "gold-api", stamp,
                    "gold-api.com XAU", "ذهب وفضة", fact=FACTS["الأونصة (عالمي)"]))
    try:
        ag = get_json("https://api.gold-api.com/price/XAG")
        out.append(item("الفضة (أونصة عالمية)", "${:,.2f}".format(float(ag["price"])), "gold-api",
                        stamp, "gold-api.com XAG", "ذهب وفضة", fact=FACTS["الفضة (أونصة عالمية)"]))
    except Exception as e:
        print("fail silver: %s" % e, file=sys.stderr)
    return out


# ------------------------------------------------------------------ markets
INDEX_NAMES = {"EGX30": "EGX30", "EGX70EWI": "EGX70", "EGX100EWI": "EGX100",
               "EGX30CAPPED": "EGX30 محدد"}
INDEX_SYMBOLS = ["EGX:EGX30", "EGX:EGX70EWI", "EGX:EGX100EWI"]  # (٣١/١٢) الرابع بقى EGX33 الشريعة — إيهاب طلبه
TV_SHORT = "TradingView متأخر 15 د"


def egx():
    body = json.dumps({"symbols": {"tickers": INDEX_SYMBOLS},
                       "columns": ["close", "change"]}).encode()
    req = urllib.request.Request("https://scanner.tradingview.com/egypt/scan", data=body,
                                 headers=dict(UA, **{"Content-Type": "application/json"}))
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.loads(r.read().decode())
    stamp = hhmm()
    out = []
    for row in d.get("data", []):
        sym = row["s"].split(":")[-1]
        close, chg = row["d"][:2]
        if not close:
            continue
        nm = INDEX_NAMES.get(sym, sym)
        out.append(item(nm, "{:,.0f} ({:+.2f}%)".format(close, chg),
                        TV_SHORT, stamp, "tradingview %s (delayed 15m)" % row["s"], "بورصة ونفط",
                        fact=FACTS.get(nm)))
    if not out:
        raise ValueError("no index rows")
    return out


def brent():
    body = json.dumps({"symbols": {"tickers": ["TVC:UKOIL"]}, "columns": ["close", "change"]}).encode()
    req = urllib.request.Request("https://scanner.tradingview.com/global/scan", data=body,
                                 headers=dict(UA, **{"Content-Type": "application/json"}))
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.loads(r.read().decode())
    close, chg = d["data"][0]["d"][:2]
    return [item("برنت", "${:.2f} ({:+.2f}%)".format(close, chg), TV_SHORT, hhmm(),
                 "tradingview TVC:UKOIL (delayed 15m)", "بورصة ونفط", fact=FACTS["برنت"])]


def egx33():
    """EGX33 (الشريعة) — the value published on FoudaLens' index page, with its session date."""
    h = get_html("https://foudalens.com/ar/indices/EGX_SHARIAH")
    t = text_of(h)
    m = re.search(r"مؤشر EGX33 للشريعة الآن: ([\d,\.]+) نقطة ?\( ?([+-]?[\d\.]+)%", t)
    if not m:
        raise ValueError("no EGX33 value on the page")
    val = float(m.group(1).replace(",", ""))
    chg = float(m.group(2))
    if not (100 < val < 100000):
        raise ValueError("implausible EGX33 = %s" % val)
    md = re.search(r"جلسة (\d{1,2}) (\S+) (\d{4})", t)
    when = "%s %s" % (md.group(1), md.group(2)) if md else hhmm()
    return [item("EGX33 الشريعة", "{:,.0f} ({:+.2f}%)".format(val, chg), "FoudaLens", when,
                 "foudalens.com/ar/indices/EGX_SHARIAH (آخر جلسة)", "بورصة ونفط",
                 fact=FACTS["EGX33 الشريعة"])]


# ------------------------------------------------------------------ weather
GOVERNORATES = [
    ("الإسكندرية", 31.20, 29.92), ("البحيرة", 31.03, 30.47), ("كفر الشيخ", 31.11, 30.94),
    ("الدقهلية", 31.04, 31.38), ("دمياط", 31.42, 31.81), ("بورسعيد", 31.26, 32.30),
    ("الغربية", 30.79, 31.00), ("المنوفية", 30.55, 31.01), ("الشرقية", 30.59, 31.50),
    ("الإسماعيلية", 30.60, 32.27), ("السويس", 29.97, 32.53), ("شمال سيناء", 31.13, 33.80),
    ("جنوب سيناء", 28.24, 33.62), ("القاهرة", 30.04, 31.24), ("الجيزة", 30.01, 31.21),
    ("القليوبية", 30.46, 31.18), ("الفيوم", 29.31, 30.84), ("بني سويف", 29.07, 31.10),
    ("المنيا", 28.10, 30.75), ("أسيوط", 27.18, 31.18), ("سوهاج", 26.56, 31.69),
    ("قنا", 26.16, 32.72), ("الأقصر", 25.69, 32.64), ("أسوان", 24.09, 32.90),
    ("البحر الأحمر", 27.26, 33.81), ("الوادي الجديد", 25.44, 30.55), ("مطروح", 31.35, 27.24),
]


WMO = {
    0: "صحو", 1: "صحو غالبًا", 2: "غائم جزئي", 3: "غائم",
    45: "شبورة", 48: "شبورة متجمدة",
    51: "رش خفيف", 53: "رش", 55: "رش غزير",
    56: "رش متجمد", 57: "رش متجمد غزير",
    61: "مطر خفيف", 63: "مطر", 65: "مطر غزير",
    66: "مطر متجمد", 67: "مطر متجمد غزير",
    71: "تلج خفيف", 73: "تلج", 75: "تلج غزير", 77: "حبيبات تلج",
    80: "زخات خفيفة", 81: "زخات مطر", 82: "زخات غزيرة",
    85: "زخات تلج", 86: "زخات تلج غزيرة",
    95: "رعد وبرق", 96: "رعد وبرق مع تلج", 99: "رعد قوي مع تلج",
}


def weather_fetch():
    """One Open-Meteo request for the 27 governorates: current conditions + today's high/low."""
    lats = ",".join("%.2f" % g[1] for g in GOVERNORATES)
    lons = ",".join("%.2f" % g[2] for g in GOVERNORATES)
    url = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
           "&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m"
           "&daily=temperature_2m_max,temperature_2m_min&timezone=Africa/Cairo&forecast_days=1"
           % (lats, lons))
    d = get_json(url, timeout=25)
    rows = d if isinstance(d, list) else [d]
    if len(rows) != len(GOVERNORATES):
        raise ValueError("got %d rows for %d governorates" % (len(rows), len(GOVERNORATES)))
    stamp = hhmm()
    out = []
    for (name, _, _), r in zip(GOVERNORATES, rows):
        cur = r.get("current") or {}
        day = r.get("daily") or {}
        mx = day.get("temperature_2m_max", [None])[0]
        mn = day.get("temperature_2m_min", [None])[0]
        code = cur.get("weather_code")
        out.append({
            "name": name,
            "temp": None if cur.get("temperature_2m") is None else int(round(cur["temperature_2m"])),
            "feels": None if cur.get("apparent_temperature") is None else int(round(cur["apparent_temperature"])),
            "max": None if mx is None else int(round(mx)),
            "min": None if mn is None else int(round(mn)),
            "cond": WMO.get(code, "—") if code is not None else "—",
            "humidity": None if cur.get("relative_humidity_2m") is None else int(round(cur["relative_humidity_2m"])),
            "wind": None if cur.get("wind_speed_10m") is None else int(round(cur["wind_speed_10m"])),
            "at": stamp,
            "source": "open-meteo.com",
            "fact": WEATHER_FACT,
        })
    return out


def weather_all(places):
    out = []
    for p in places:
        if p["max"] is None or p["min"] is None:
            continue
        out.append(item(p["name"], "%d° / %d°" % (p["max"], p["min"]), "Open-Meteo", p["at"],
                        "open-meteo.com", "طقس", fact=WEATHER_FACT))
    if not out:
        raise ValueError("no weather rows")
    return out


# ----------------------------------------------------------------- world markets
WORLD = [
    ("أمريكا", [
        ("S&P 500", "SP:SPX"), ("ناسداك", "NASDAQ:IXIC"),
        ("داو جونز", "DJ:DJI"), ("راسل 2000", "TVC:RUT"),
    ]),
    ("أوروبا", [
        ("فوتسي 100", "FTSE:UKX"), ("داكس", "XETR:DAX"), ("كاك 40", "EURONEXT:PX1"),
        ("يورو ستوكس 50", "TVC:SX5E"), ("إيبكس 35", "BME:IBC"), ("فوتسي إم آي بي", "TVC:FTMIB"),
    ]),
    ("الخليج", [
        ("تداول السعودية", "TADAWUL:TASI"), ("دبي", "DFM:DFMGI"), ("أبوظبي", "ADX:FADGI"),
        ("قطر", "QSE:GNRI"), ("الكويت", "KSE:BKP"), ("مسقط", "MSX:MSX30"),
        ("البحرين", "BAHRAIN:BHBX"),
    ]),
    ("آسيا", [
        ("نيكاي", "TVC:NI225"), ("هانج سنج", "TVC:HSI"), ("شنغهاي", "SSE:000001"),
    ]),
    ("السلع", [
        ("برنت", "TVC:UKOIL"), ("غرب تكساس", "TVC:USOIL"), ("الذهب", "TVC:GOLD"),
        ("الفضة", "TVC:SILVER"), ("النحاس", "COMEX:HG1!"),
    ]),
]

DELAY = {"streaming": "لحظي", "delayed_streaming_600": "متأخر 10 د",
         "delayed_streaming_900": "متأخر 15 د"}

WORLD_FACTS = {
    "S&P 500": "مؤشر S&P 500 بيضم 500 شركة أمريكية كبيرة، وهو الأكتر متابعة في العالم كمقياس لسوق الأسهم الأمريكية.",
    "ناسداك": "مؤشر ناسداك بيتركّز على شركات التكنولوجيا، وعشان كده بيتحرك مع أخبار التكنولوجيا أكتر من غيره.",
    "داو جونز": "داو جونز من أقدم مؤشرات البورصة الأمريكية، وبيضم عدد محدود من الشركات الكبيرة.",
    "راسل 2000": "راسل 2000 بيقيس أداء الشركات الأمريكية الصغيرة، وبيتحرك أكتر من المؤشرات الكبيرة وقت التوتر.",
    "فوتسي 100": "فوتسي 100 بيضم أكبر 100 شركة في بورصة لندن، وكتير منها بياخد أرباحه من بره بريطانيا.",
    "داكس": "داكس هو المؤشر الرئيسي للبورصة الألمانية، وألمانيا أكبر اقتصاد في أوروبا.",
    "كاك 40": "كاك 40 هو مؤشر البورصة الفرنسية الرئيسي، وبيضم أكبر 40 شركة فرنسية.",
    "يورو ستوكس 50": "يورو ستوكس 50 بيضم 50 شركة كبيرة من منطقة اليورو، فبيقيس أداء المنطقة كلها مش بلد واحدة.",
    "إيبكس 35": "إيبكس 35 هو مؤشر البورصة الإسبانية الرئيسي.",
    "فوتسي إم آي بي": "فوتسي إم آي بي هو مؤشر البورصة الإيطالية الرئيسي.",
    "تداول السعودية": "تداول هي البورصة السعودية، وهي أكبر سوق أسهم في المنطقة العربية.",
    "دبي": "مؤشر سوق دبي المالي بيقيس أداء الشركات المدرجة في بورصة دبي.",
    "أبوظبي": "مؤشر FTSE ADX العام بيقيس أداء سوق أبوظبي للأوراق المالية.",
    "قطر": "مؤشر بورصة قطر بيقيس أداء الشركات المدرجة في السوق القطري.",
    "الكويت": "مؤشر بورصة الكويت بيقيس أداء السوق الكويتي، ومؤشر «السوق الأول» بيضم الشركات الأكبر.",
    "مسقط": "مؤشر مسقط 30 بيضم أكبر 30 شركة في بورصة مسقط.",
    "نيكاي": "نيكاي 225 هو المؤشر الرئيسي للبورصة اليابانية، وبيضم 225 شركة كبيرة.",
    "هانج سنج": "هانج سنج هو مؤشر بورصة هونج كونج، وبيتأثر بأخبار الصين وأسواقها.",
    "شنغهاي": "مؤشر شنغهاي المركّب بيقيس أداء بورصة شنغهاي في الصين.",
    "برنت": FACTS["برنت"],
    "غرب تكساس": "غرب تكساس خام أمريكي أخف من برنت، وبيتسعّر في بورصة نيويورك، والفرق بينه وبين برنت بيتحدد بالعرض والطلب والنقل.",
    "الذهب": "الذهب بيتسعّر عالميًا بالأونصة بالدولار، وسعره المحلي في أي بلد بيتأثر بسعر صرفه.",
    "الفضة": FACTS["الفضة (أونصة عالمية)"],
    "النحاس": "النحاس من أهم المعادن الصناعية، وسعره بيُعتبر مؤشر على حالة الاقتصاد العالمي لأنه بيدخل في الكهرباء والبناء.",
}


def world_markets():
    """Global indices and commodities straight from TradingView's scanner, grouped by region."""
    syms = [sym for _, rows in WORLD for _, sym in rows]
    body = json.dumps({"symbols": {"tickers": syms},
                       "columns": ["close", "change", "update_mode", "description"]}).encode()
    req = urllib.request.Request("https://scanner.tradingview.com/global/scan", data=body,
                                 headers=dict(UA, **{"Content-Type": "application/json"}))
    with urllib.request.urlopen(req, timeout=25) as r:
        d = json.loads(r.read().decode())
    got = {}
    for row in d.get("data", []):
        close, chg, mode, desc = row["d"][:4]
        if close is None:
            continue
        got[row["s"]] = {"value": close, "change": chg, "delay": DELAY.get(mode, "متأخر"),
                         "desc": desc}
    stamp = hhmm()
    regions, missing = [], []
    for name, rows in WORLD:
        items = []
        for label, sym in rows:
            g = got.get(sym)
            if not g:
                missing.append(label + " (" + sym + ")")
                continue
            items.append({"name": label, "sym": sym, "value": g["value"],
                          "change": g["change"], "delay": g["delay"],
                          "at": stamp, "source": "tradingview " + sym,
                          "fact": WORLD_FACTS.get(label)})
        if items:
            regions.append({"name": name, "items": items})
    for m in missing:
        print("fail world index: %s has no quote on the source" % m, file=sys.stderr)
    if not regions:
        raise ValueError("no world indices at all")
    return {"generated_at": datetime.datetime.now(CAIRO).isoformat(),
            "source": "tradingview.com", "regions": regions, "missing": missing}


def first_ok(chain, key):
    for name, fn in chain:
        try:
            r = fn()
            _mark(key, True)
            print("ok %s via %s" % (key, name), file=sys.stderr)
            return r
        except Exception as e:
            _mark(key, False)
            print("fail %s via %s: %s" % (key, name, e), file=sys.stderr)
    return None


SPORT_API = ("https://webws.365scores.com/web/games/?appTypeId=5&langId=27"
              "&timezoneName=Africa/Cairo&userCountryId=63&sports=1"
              "&startDate={d}&endDate={d}")
SPORT_LEAGUES = ("الدوري المصري", "دوري أبطال أفريقيا", "دوري أبطال أوروبا", "الدوري الإنجليزي",
                 "الدوري الإسباني", "الدوري الإيطالي", "الدوري الألماني", "الدوري الفرنسي",
                 "الدوري السعودي")


GAME_API = ("https://webws.365scores.com/web/game/?appTypeId=5&langId=27"
            "&timezoneName=Africa/Cairo&userCountryId=63&gameId=%s")


def _scorers_for(gid):
    """أهداف الماتش ومسجليها من نفس المصدر — مفيش تخمين."""
    try:
        j = get_json(GAME_API % gid)
    except Exception as e:
        print("fail game %s: %s" % (gid, e), file=sys.stderr)
        return None
    g = j.get("game") or {}
    members = {}
    for m in (g.get("members") or []):
        members[m.get("id")] = m.get("shortName") or m.get("name") or ""
    comps = {c.get("id"): c.get("name") for c in (j.get("competitions") or [])}
    home = (g.get("homeCompetitor") or {})
    away = (g.get("awayCompetitor") or {})
    side = {home.get("id"): home.get("name"), away.get("id"): away.get("name")}
    goals = []
    for e in (g.get("events") or []):
        et = (e.get("eventType") or {}).get("name") or ""
        if "هدف" not in et:
            continue
        who = members.get(e.get("playerId")) or ""
        team = side.get(e.get("competitorId")) or comps.get(e.get("competitionId")) or ""
        own = "عكسي" in et
        goals.append({"player": who, "minute": e.get("gameTimeDisplay") or "",
                      "team": team, "own": own})
    return goals


SPORT_STORE = os.path.join(HERE, "sport_results.json")


def _sport_store_load():
    try:
        d = json.load(open(SPORT_STORE, encoding="utf-8"))
        return [m for m in (d.get("matches") or []) if m.get("key")]
    except Exception:
        return []


def _sport_store_save(rows):
    try:
        with open(SPORT_STORE, "w", encoding="utf-8") as f:
            # المخزن دائم: مفيش مسح — الماتش المنتهي بيفضل مسجّل، والمعروض هو أحدث ٦ بس
            json.dump({"generated_at": datetime.datetime.now(CAIRO).isoformat(),
                       "source": "365scores.com", "matches": rows}, f, ensure_ascii=False, indent=1)
    except Exception as e:
        print("fail sport store save: %s" % e, file=sys.stderr)


def sport_results(limit=6):
    """الماتشات المنتهية بس، الأحدث الأول.

    الماتش المنتهي بيفضل في المخزن لحد ما ماتش أحدث ياخد مكانه — مفيش حذف
    بمرور الوقت ولا عند منتصف الليل؛ اللي بيخرج هو الأقدم لما العدد يعدّي الحد.
    """
    store = {m["key"]: m for m in _sport_store_load()}
    today = datetime.datetime.now(CAIRO).date()
    for delta in range(0, 11):
        d = (today - datetime.timedelta(days=delta)).strftime("%d/%m/%Y")
        try:
            j = get_json(SPORT_API.format(d=d))
        except Exception as e:
            print("fail sport results %s: %s" % (d, e), file=sys.stderr)
            continue
        comps = {c.get("id"): c for c in j.get("competitions", [])}
        for g in j.get("games", []):
            st = (g.get("statusText") or "").strip()
            if not (st.startswith("انتهت") or "ركلات الترجيح" in st):
                continue
            h = g.get("homeCompetitor") or {}
            a = g.get("awayCompetitor") or {}
            hs, as_ = h.get("score"), a.get("score")
            if hs is None or as_ is None:
                continue
            comp = (comps.get(g.get("competitionId")) or {}).get("name") or (g.get("competitionDisplayName") or "")
            if comp not in SPORT_LEAGUES:
                continue
            start_iso = g.get("startTime") or ""
            key = "%s|%s|%s" % (h.get("name"), a.get("name"), start_iso[:16])
            if key in store:
                store[key].update({"hs": hs, "as_": as_, "state": "انتهت"})
                continue
            try:
                sd = datetime.datetime.fromisoformat(start_iso)
                when = "%d %s" % (sd.day, MONTHS[sd.month - 1])
                ko = sd.astimezone(CAIRO).strftime("%H:%M")
            except Exception:
                when, ko = "", ""
            store[key] = {"key": key, "home": h.get("name") or "", "away": a.get("name") or "",
                          "hs": hs, "as_": as_, "comp": comp, "when": when, "kickoff": ko,
                          "start": start_iso, "gid": g.get("id"), "state": "انتهت",
                          "league_rank": SPORT_LEAGUES.index(comp)}
    rows = sorted(store.values(), key=lambda m: ((m.get("start") or ""), -m.get("league_rank", 99)), reverse=True)
    _sport_store_save(rows)
    picked = rows[:limit]
    fmt = lambda v: ("%d" % v) if float(v) == int(v) else ("%.1f" % v)
    details = {}
    try:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=6) as ex:
            for gid, res in zip([m.get("gid") for m in picked], ex.map(_scorers_for, [m.get("gid") for m in picked])):
                details[gid] = res
    except Exception as e:
        print("fail sport details: %s" % e, file=sys.stderr)
    out = []
    for m in picked:
        score = "\u2066%s - %s\u2069" % (fmt(m["hs"]), fmt(m["as_"]))
        note = "انتهت" + (" · " + m["when"] if m.get("when") else "") + (" · " + m["kickoff"] if m.get("kickoff") else "")
        it = item("%s × %s" % (m["home"], m["away"]), score, m.get("comp") or "", hhmm(),
                  "365scores.com", "رياضة", note=note)
        it["comp"] = m.get("comp") or ""
        it["match_date"] = m.get("when") or ""
        it["kickoff_time"] = m.get("kickoff") or ""
        it["state"] = "انتهت"
        it["home"] = m["home"]
        it["away"] = m["away"]
        goals = details.get(m.get("gid"))
        if goals is not None:
            it["scorers"] = goals
        out.append(it)
    return out


EG_TEAMS = ("الأهلي", "الزمالك", "بيراميدز", "المصري", "إنبي", "سموحة", "المقاولون",
            "الاتحاد السكندري", "الإسماعيلي", "الجونة", "سيراميكا", "فاركو", "طلائع الجيش",
            "غزل المحلة", "البنك الأهلي", "مودرن سبورت", "بتروجت", "الداخلية", "أسوان",
            "المحلة", "النجوم", "حرس الحدود", "منتخب مصر", "الاتحاد", "الإنتاج")


def sport_fixtures(limit=40):
    """مواعيد ماتشات النهاردة اللي لسه ما بدأتش — التوقيت من المصدر بتوقيت القاهرة."""
    today = datetime.datetime.now(CAIRO)
    d = today.strftime("%d/%m/%Y")
    j = get_json(SPORT_API.format(d=d))
    comps = {c.get("id"): c.get("name") for c in j.get("competitions", [])}
    now = datetime.datetime.now(CAIRO)
    found, seen = [], set()
    for g in j.get("games", []):
        st = (g.get("statusText") or "").strip()
        if st != "لم تبدأ":
            continue
        raw = g.get("startTime") or ""
        try:
            sd = datetime.datetime.fromisoformat(raw)
        except Exception:
            continue
        if sd.tzinfo is None:
            sd = sd.replace(tzinfo=CAIRO)
        sd = sd.astimezone(CAIRO)
        if sd <= now or sd.date() != now.date():
            continue
        comp = comps.get(g.get("competitionId")) or (g.get("competitionDisplayName") or "")
        if comp not in SPORT_LEAGUES:
            continue
        h = (g.get("homeCompetitor") or {}).get("name") or ""
        a = (g.get("awayCompetitor") or {}).get("name") or ""
        if not h or not a:
            continue
        key = (h, a, sd.strftime("%H:%M"))
        if key in seen:
            continue
        seen.add(key)
        eg = comp == "الدوري المصري" or any(t in h or t in a for t in EG_TEAMS)
        found.append({"home": h, "away": a, "league": comp, "time": sd.strftime("%H:%M"),
                      "sort": sd.strftime("%H:%M"), "eg": eg})
    found.sort(key=lambda x: x["sort"])
    return found[:limit]


def fixture_items(matches, at):
    out = []
    for m in matches:
        out.append(item("%s × %s" % (m["home"], m["away"]), m["time"], "", at,
                        "365scores.com", "رياضة",
                        note="النهاردة " + m["time"] + " · " + m["league"],
                        kickoff=True))
        out[-1]["comp"] = m["league"]
        out[-1]["match_date"] = datetime.datetime.now(CAIRO).strftime("%d ") + MONTHS[datetime.datetime.now(CAIRO).month - 1] + datetime.datetime.now(CAIRO).strftime(" %Y")
        out[-1]["kickoff_time"] = m["time"]
        out[-1]["state"] = "لسه مابدأش"
    return out


def main():
    items = []

    cur = first_ok([("masrawy+er-api", currencies)], "currencies")
    if cur:
        items.extend(cur)

    gold = first_ok([("masrawy", masrawy_gold)], "gold")
    bars = first_ok([("sabayek", gold_bars)], "bars") or []
    if gold:
        for k in ("24", "21", "18"):
            if k in gold:
                items.append(gold[k])
            if k == "24":          # the only karat whose bar prices are published
                items.extend(bars)
        for k in ("pound", "ounce"):
            if k in gold:
                items.append(gold[k])
    elif bars:
        items.extend(bars)
    metals = first_ok([("gold-api", metals_world)], "metals")
    if metals:
        items.extend(metals)

    idx = first_ok([("tradingview", egx)], "egx")
    if idx:
        items.extend(idx)
    sh = first_ok([("foudalens", egx33)], "egx33")
    if not sh:
        # (٣١/١٢) الرابع = الشريعة. لو المصدر مقفول: آخر قراءة منشورة بنفس وقتها
        # (زي الطقس) بدل ما الرقم يختفي، ولو مفيش قراءة قديمة نعرض «—» بالسبب.
        prev = None
        try:
            old_doc = json.load(open(os.path.join(HERE, "numbers.json"), encoding="utf-8"))
            for it0 in (old_doc.get("items") or []):
                if (it0.get("label") or "").startswith("EGX33") and (it0.get("value") or "") not in ("", "—"):
                    prev = it0
                    break
        except Exception:
            prev = None
        if prev:
            keep = dict(prev)
            keep["note"] = "آخر قراءة منشورة — المصدر مش متاح دلوقتي"
            sh = [keep]
        else:
            sh = [item("EGX33 الشريعة", "—", "مصدر مقفول", hhmm(),
                       "foudalens.com/ar/indices/EGX_SHARIAH — مش متاح دلوقتي",
                       "بورصة ونفط", fact=FACTS["EGX33 الشريعة"])]
    items.extend(sh)
    oil = first_ok([("tradingview", brent)], "brent")
    if oil:
        items.extend(oil)

    sport = first_ok([("365scores", sport_results)], "sport") or []
    if sport:
        items.extend(sport)

    fx = first_ok([("365scores", sport_fixtures)], "fixtures") or []
    if fx:
        with open(os.path.join(HERE, "fixtures.json"), "w", encoding="utf-8") as f:
            json.dump({"generated_at": datetime.datetime.now(CAIRO).isoformat(),
                       "source": "365scores.com", "date": datetime.datetime.now(CAIRO).strftime("%Y-%m-%d"),
                       "matches": [{"home": m["home"], "away": m["away"], "league": m["league"],
                                    "time": m["time"], "eg": m["eg"]} for m in fx]},
                      f, ensure_ascii=False, indent=1)
        print("fixtures.json %d matches" % len(fx), file=sys.stderr)
        # ماتشات لسه ما بدأتش مش بتنزل في شريط الأرقام — الشريط للمنتهية بس

    places = first_ok([("open-meteo-all", weather_fetch)], "weather")
    fresh = bool(places)
    if not places:
        # مصدر الطقس فشل: نعرض آخر قراءة محفوظة بنفس وقتها بدل ما تاب الطقس يفضى
        try:
            old = json.load(open(os.path.join(HERE, "weather.json"), encoding="utf-8"))
            places = old.get("places") or []
            if places:
                print("weather: reusing last saved reading from %s" % old.get("generated_at", "?"),
                      file=sys.stderr)
        except Exception:
            places = []
    if places:
        items.extend(weather_all(places))
    if fresh and places:
        with open(os.path.join(HERE, "weather.json"), "w", encoding="utf-8") as f:
            json.dump({"generated_at": datetime.datetime.now(CAIRO).isoformat(),
                       "source": "open-meteo.com", "places": places}, f, ensure_ascii=False, indent=1)
        print("weather.json %d places" % len(places), file=sys.stderr)

    wm = first_ok([("tradingview", world_markets)], "world")
    if wm:
        with open(os.path.join(HERE, "world.json"), "w", encoding="utf-8") as f:
            json.dump(wm, f, ensure_ascii=False, indent=1)
        print("world.json " + " ".join("%s=%d" % (r["name"], len(r["items"])) for r in wm["regions"]),
              file=sys.stderr)

    # (٣١/١٢) ممنوع سطر يتكرر: مفتاح (المجموعة + الاسم + المصدر) — EGX33 كان بيطلع مرتين
    _seen, _uniq = set(), []
    for _it in items:
        _k = (_it.get("group"), _it.get("label"), _it.get("source"))
        if _k in _seen:
            continue
        _seen.add(_k)
        _uniq.append(_it)
    if len(_uniq) != len(items):
        print("dedupe numbers: %d → %d" % (len(items), len(_uniq)), file=sys.stderr)
    items = _uniq
    counts = {}
    for it in items:
        counts[it["group"]] = counts.get(it["group"], 0) + 1
    out = {"generated_at": datetime.datetime.now(CAIRO).isoformat(), "items": items}
    with open(os.path.join(HERE, "numbers.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("items " + " ".join("%s=%d" % (k, v) for k, v in counts.items()) + " total=%d" % len(items),
          file=sys.stderr)
    print(json.dumps(out, ensure_ascii=False))


    try:
        import subprocess as _sp
        # (٢/١) بنطبع نتيجة البناء بدل ما تفضل صامتة — كان بيقفل الملف ساعات من غير أي أثر في اللوج.
        _r = _sp.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'egfixtures.py')],
                     timeout=60, stdout=_sp.DEVNULL, stderr=_sp.PIPE)
        print('egfixtures rc=%d%s' % (_r.returncode, (' | ' + _r.stderr.decode('utf-8', 'ignore')[-160:]) if _r.returncode else ''), file=sys.stderr)
    except Exception as _e:
        print('egfixtures skip %s' % str(_e)[:80], file=sys.stderr)

if __name__ == "__main__":
    main()
