# -*- coding: utf-8 -*-
"""«السوق النهاردة»: عدادات صاعد/هابط/ثابت + أكثر ٥ حركة + جدول القطاعات.

كل الأرقام مشتقة من أسعار منشورة (fundamentals.json من TradingView) ومن تصنيف القطاعات
المنشور على مباشر (companies_profile.json). متوسط تغير القطاع مكتوب صريح إنه متوسط.
"""
import json, datetime, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CAIRO = datetime.timezone(datetime.timedelta(hours=2))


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

    rows = []
    for sym, v in items.items():
        close = v.get("close")
        chg = v.get("change")
        if close is None or chg is None:
            continue
        rows.append({"sym": sym, "name": names.get(sym) or sym, "close": close,
                     "change": chg, "volume": v.get("volume"),
                     "mcap": v.get("market_cap_basic"),
                     "sector": (prof.get(sym) or {}).get("sector_ar") or ""})
    if not rows:
        print("market: no rows", file=sys.stderr)
        return

    up = sum(1 for r in rows if r["change"] > 0.0001)
    down = sum(1 for r in rows if r["change"] < -0.0001)
    flat = len(rows) - up - down

    movers = sorted(rows, key=lambda r: -abs(r["change"]))[:5]
    movers = [{"sym": r["sym"], "name": r["name"], "close": r["close"],
               "change": round(r["change"], 2), "volume": r["volume"]} for r in movers]

    sec = {}
    for r in rows:
        s = r["sector"]
        if not s:
            continue
        e = sec.setdefault(s, {"sum": 0.0, "n": 0, "up": 0, "down": 0})
        e["sum"] += r["change"]
        e["n"] += 1
        if r["change"] > 0:
            e["up"] += 1
        elif r["change"] < 0:
            e["down"] += 1
    sectors = [{"name": k, "change": round(v["sum"] / v["n"], 2), "count": v["n"],
                "up": v["up"], "down": v["down"]}
               for k, v in sec.items() if v["n"] >= 3]
    sectors.sort(key=lambda s: -s["change"])

    doc = {"generated_at": datetime.datetime.now(CAIRO).isoformat(),
           "source": "أسعار TradingView (متأخرة 15 د) + تصنيف قطاعات مباشر",
           "note": "تغير القطاع = متوسط تغير أسهمه المنشور، مش رقم منشور من مصدر.",
           "counts": {"up": up, "down": down, "flat": flat, "total": len(rows)},
           "movers": movers, "sectors": sectors}
    json.dump(doc, open(os.path.join(HERE, "market.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("market.json up=%d down=%d flat=%d sectors=%d movers=%d" % (up, down, flat, len(sectors), len(movers)),
          file=sys.stderr)


if __name__ == "__main__":
    main()
