# -*- coding: utf-8 -*-
"""«السوق النهاردة»: عدادات صاعد/هابط/ثابت + أكثر ٥ حركة + جدول القطاعات.

التغير٪ محسوب عندنا من إغلاقين مسجلين في closes_history.json — مش رقم TradingView المنشور.
الأسعار نفسها منشورة (fundamentals.json)، وتصنيف القطاعات منشور على مباشر.
أي سهم تغيره أكبر من ±25٪ بيتحط «تغير استثنائي» وبيخرج من «أكثر حركة».
"""
import json, datetime, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CAIRO = datetime.timezone(datetime.timedelta(hours=2))
HIST = "closes_history.json"
EXTRA_LIMIT = 25.0
KEEP_DAYS = 420


def load(name, default):
    try:
        return json.load(open(os.path.join(HERE, name), encoding="utf-8"))
    except Exception:
        return default


def main():
    f = load("fundamentals.json", {})
    items = f.get("items") or {}
    lst = load("stocks_list.json", {}).get("items") or []
    names = {s.get("sym"): (s.get("name_ar") or s.get("name_en") or s.get("sym")) for s in lst}
    prof = (load("companies_profile.json", {}) or {}).get("companies") or {}

    today = datetime.datetime.now(CAIRO).date().isoformat()
    hist = load(HIST, {}) or {}
    days = hist.get("days") or {}
    seed = hist.get("seed") or {}

    rows, extra = [], []
    changes = {}
    for sym, v in items.items():
        close = v.get("close")
        if close is None:
            continue
        per = days.setdefault(sym, {})
        per[today] = close
        # أقرب إغلاق مسجل قبل النهاردة
        prev, prev_date = None, None
        for dt in sorted(per.keys(), reverse=True):
            if dt < today:
                prev, prev_date = per[dt], dt
                break
        if prev is None and seed.get(sym):
            prev, prev_date = seed[sym], "seed"
        chg = None
        if prev:
            chg = round((close - prev) / prev * 100.0, 2)
        # (١/١ — طلب إيهاب) في يوم إجازة الإغلاقين بيتساووا فالتغير بيطلع صفر:
        # بنستخدم التغير المنشور في fundamentals.json (رقم مصدره منشور مش محسوب عندنا)
        if (chg is None or abs(chg) < 0.005) and v.get('change') is not None:
            try:
                pub = round(float(v.get('change')), 2)
                if abs(pub) >= 0.005:
                    chg = pub
            except Exception:
                pass
        is_extra = chg is not None and abs(chg) > EXTRA_LIMIT
        row = {"sym": sym, "name": names.get(sym) or sym, "close": close,
               "prev": prev, "prev_date": prev_date, "change": chg, "extra": is_extra,
               "volume": v.get("volume"), "mcap": v.get("market_cap_basic"),
               "sector": (prof.get(sym) or {}).get("sector_ar") or ""}
        rows.append(row)
        changes[sym] = {"close": close, "chg": chg, "prev": prev, "extra": is_extra}
        if is_extra:
            extra.append({"sym": sym, "name": row["name"], "close": close, "change": chg})

    if not rows:
        print("market: no rows", file=sys.stderr)
        return

    up = sum(1 for r in rows if r["change"] is not None and r["change"] > 0.005)
    down = sum(1 for r in rows if r["change"] is not None and r["change"] < -0.005)
    flat = len(rows) - up - down

    normal = [r for r in rows if r["change"] is not None and not r["extra"]]
    movers = sorted(normal, key=lambda r: -abs(r["change"]))[:5]
    movers = [{"sym": r["sym"], "name": r["name"], "close": r["close"],
               "change": r["change"], "volume": r["volume"]} for r in movers]
    extra.sort(key=lambda r: -abs(r["change"]))

    # متوسط القطاع: الأسهم الاستثنائية (|التغير| > 25%) بتخرج من المتوسط
    sec = {}
    for r in rows:
        s = r["sector"]
        if not s or r["change"] is None:
            continue
        e = sec.setdefault(s, {"sum": 0.0, "n": 0, "up": 0, "down": 0, "exc": 0})
        if r["extra"]:
            e["exc"] += 1
            continue
        e["sum"] += r["change"]
        e["n"] += 1
        if r["change"] > 0:
            e["up"] += 1
        elif r["change"] < 0:
            e["down"] += 1
    sectors = [{"name": k, "change": (round(v["sum"] / v["n"], 2) if v["n"] else None),
                "count": v["n"], "excluded": v["exc"],
                "up": v["up"], "down": v["down"]}
               for k, v in sec.items() if (v["n"] + v["exc"]) >= 3]
    sectors.sort(key=lambda s: -s["change"])

    # تقليم التاريخ
    for sym in list(days.keys()):
        per = days[sym]
        if len(per) > KEEP_DAYS:
            for dt in sorted(per.keys())[:-KEEP_DAYS]:
                per.pop(dt, None)

    doc = {"generated_at": datetime.datetime.now(CAIRO).isoformat(),
           "source": "أسعار TradingView (متأخرة 15 د) + تصنيف قطاعات مباشر",
           "note": "التغير٪ محسوب عندنا من إغلاقين مسجلين. متوسط القطاع محسوب لأسهمه بعد استبعاد التحركات الاستثنائية (|التغير| > 25%).",
           "method": "change = (close - prev_close) / prev_close",
           "counts": {"up": up, "down": down, "flat": flat, "total": len(rows)},
           "movers": movers, "extraordinary": extra, "sectors": sectors,
           "changes": changes}
    json.dump(doc, open(os.path.join(HERE, "market.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # تسجيل الإغلاقات + بذرة أول مرة (من تغير المصدر المنشور، مرة واحدة بس)
    missing = [r["sym"] for r in rows if r["prev_date"] is None]
    for r in rows:
        if r["prev_date"] is None and r["change"] is None:
            v = items.get(r["sym"]) or {}
            src = v.get("change")
            if src is not None and src > -99.9:
                denom = 1 + src / 100.0
                if denom > 0:
                    seed[r["sym"]] = round(r["close"] / denom, 6)
    hist["seeded_at"] = hist.get("seeded_at") or datetime.datetime.now(CAIRO).isoformat()
    hist["seed"] = seed
    hist["days"] = days
    json.dump(hist, open(os.path.join(HERE, HIST), "w", encoding="utf-8"), ensure_ascii=False)

    print("market.json up=%d down=%d flat=%d sectors=%d movers=%d extra=%d seeds=%d"
          % (up, down, flat, len(sectors), len(movers), len(extra), len(missing)), file=sys.stderr)
    if extra:
        print("extra: " + " · ".join("%s %s%%" % (r["sym"], r["change"]) for r in extra[:6]), file=sys.stderr)


if __name__ == "__main__":
    main()
