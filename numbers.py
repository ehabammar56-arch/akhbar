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
            "time": "تحديث " + datetime.datetime.now(CAIRO).strftime("%H:%M"),
            "source": "open-meteo.com"}

def _html(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")

def gold_egypt():
    """Egyptian market gram prices (21k, 24k) from Masrawy's published gold page."""
    import re
    h = _html("https://www.masrawy.com/gold")
    out = []
    for k in ("21", "24"):
        m = re.search(r'"name":"سعر الذهب عيار %s","price":"(\d+)"' % k, h)
        if not m:
            raise ValueError("no karat %s" % k)
        out.append((k, int(m.group(1))))
    stamp = "تحديث " + datetime.datetime.now(CAIRO).strftime("%H:%M")
    return [{"label": "ذهب %s" % k, "value": "{:,} ج".format(v), "time": stamp,
             "source": "masrawy.com/gold"} for k, v in out]

def egx30():
    """EGX30 index close and daily change from TradingView's public scanner (15-min delayed)."""
    body = json.dumps({"symbols": {"tickers": ["EGX:EGX30"]},
                       "columns": ["close", "change"]}).encode()
    req = urllib.request.Request("https://scanner.tradingview.com/egypt/scan", data=body,
                                 headers=dict(UA, **{"Content-Type": "application/json"}))
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.loads(r.read().decode())
    close, chg = d["data"][0]["d"][:2]
    return [{"label": "EGX30",
             "value": "{:,.0f} ({:+.2f}%)".format(close, chg),
             "time": "تأخير 15 د • " + datetime.datetime.now(CAIRO).strftime("%H:%M"),
             "source": "tradingview scanner (delayed 15m)"}]

def usd_cbe():
    import re
    h = _html("https://www.cbe.org.eg/en/economic-research/statistics/exchange-rates")
    m = re.search(r'US\s*Dollar[^0-9]{0,200}([0-9]{2}\.[0-9]{2,4})', h, re.I | re.S)
    if not m:
        raise ValueError("cbe rate not in html")
    return {"label": "الدولار", "value": m.group(1) + " ج",
            "time": "تحديث " + datetime.datetime.now(CAIRO).strftime("%H:%M"),
            "source": "cbe.org.eg"}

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
            "time": "تحديث " + stamp, "source": "open.er-api.com (exchangerate-api)"}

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
        items.extend(gold_egypt())
    except Exception as e:
        print("skip gold_egypt", e, file=sys.stderr)
    for fn in (usd_cbe, usd, egx30, weather):
        try:
            r = fn()
            if isinstance(r, list):
                items.extend(r)
            else:
                items.append(r)
            if fn is usd_cbe:
                break  # CBE won; skip the public fallback
        except Exception as e:
            print("skip", fn.__name__, e, file=sys.stderr)
    out = {"generated_at": datetime.datetime.now(CAIRO).isoformat(), "items": items}
    with open("/downloads/egynews/numbers.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False))

if __name__ == "__main__":
    main()
