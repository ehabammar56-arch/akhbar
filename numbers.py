#!/usr/bin/env python3
"""Fetch verified numbers for the bottom ticker. Any item whose source fails is dropped."""
import json, urllib.request, datetime, zoneinfo, sys

CAIRO = zoneinfo.ZoneInfo("Africa/Cairo")
UA = {"User-Agent": "Mozilla/5.0 (compatible; Nabd/1.0)"}

def get(url, timeout=15):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

def fmt_time(dt):
    return dt.astimezone(CAIRO).strftime("%H:%M")

def weather():
    d = get("https://api.open-meteo.com/v1/forecast?latitude=31.11&longitude=30.94"
            "&daily=temperature_2m_max,temperature_2m_min&timezone=Africa/Cairo&forecast_days=1")
    mx = d["daily"]["temperature_2m_max"][0]
    mn = d["daily"]["temperature_2m_min"][0]
    return {"label": "كفر الشيخ", "value": "%d° / %d°" % (round(mx), round(mn)),
            "time": "تحديث " + datetime.datetime.now(CAIRO).strftime("%H:%M")}

def usd():
    d = get("https://open.er-api.com/v6/latest/USD")
    if d.get("result") != "success":
        raise ValueError("fx not ok")
    egp = d["rates"]["EGP"]
    upd = datetime.datetime.fromtimestamp(d["time_last_update_unix"], CAIRO)
    today = datetime.datetime.now(CAIRO).date()
    if upd.date() == today:
        stamp = fmt_time(upd)
    else:
        months = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو",
                  "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
        stamp = "%d %s %s" % (upd.day, months[upd.month - 1], fmt_time(upd))
    return {"label": "الدولار", "value": ("%.2f" % egp) + " ج",
            "time": "تحديث " + stamp}

def gold():
    g = get("https://api.gold-api.com/price/XAU")
    spot = float(g["price"])
    fx = get("https://open.er-api.com/v6/latest/USD")["rates"]["EGP"]
    gram24 = spot / 31.1035 * fx
    out = []
    for k, f in (("24", 1.0), ("21", 0.875)):
        out.append({"label": "ذهب %s (عالمي)" % k,
                    "value": "{:,.0f} ج".format(gram24 * f),
                    "time": "تحويل الأونصة " + datetime.datetime.now(CAIRO).strftime("%H:%M")})
    return out

def main():
    items = []
    try:
        items.extend(gold())
    except Exception as e:
        print("skip gold", e, file=sys.stderr)
    for fn in (usd, weather):
        try:
            items.append(fn())
        except Exception as e:
            print("skip", fn.__name__, e, file=sys.stderr)
    out = {"generated_at": datetime.datetime.now(CAIRO).isoformat(), "items": items}
    with open("/downloads/egynews/numbers.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False))

if __name__ == "__main__":
    main()
