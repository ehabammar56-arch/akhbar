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

def gold_egypt():
    """Egyptian market gram prices (21k, 24k) from Masrawy's published gold page."""
    import re
    h = _html("https://www.masrawy.com/gold")
    out = []
    for k in ("18", "21", "24"):
        m = re.search(r'"name":"سعر الذهب عيار %s","price":"(\d+)"' % k, h)
        if not m:
            raise ValueError("no karat %s" % k)
        out.append((k, int(m.group(1))))
    stamp = "تحديث " + datetime.datetime.now(CAIRO).strftime("%H:%M")
    return [{"label": "ذهب %s" % k, "value": "{:,} ج".format(v), "time": stamp,
             "source": "masrawy.com/gold"} for k, v in out]

def metals_world():
    out = []
    stamp = "تحديث " + datetime.datetime.now(CAIRO).strftime("%H:%M")
    g = get("https://api.gold-api.com/price/XAU")
    out.append({"label": "الأونصة", "value": "${:,.0f}".format(float(g["price"])), "time": stamp,
                "source": "gold-api.com XAU"})
    try:
        ag = get("https://api.gold-api.com/price/XAG")
        out.append({"label": "الفضة", "value": "${:,.2f}".format(float(ag["price"])), "time": stamp,
                    "source": "gold-api.com XAG"})
    except Exception as e:
        print("fail silver: %s" % e, file=sys.stderr)
    return out

def brent():
    body = json.dumps({"symbols": {"tickers": ["TVC:UKOIL"]}, "columns": ["close", "change"]}).encode()
    req = urllib.request.Request("https://scanner.tradingview.com/global/scan", data=body,
                                 headers=dict(UA, **{"Content-Type": "application/json"}))
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.loads(r.read().decode())
    close, chg = d["data"][0]["d"][:2]
    return [{"label": "برنت", "value": "${:.2f} ({:+.2f}%)".format(close, chg),
             "time": "تأخير 15 د • " + datetime.datetime.now(CAIRO).strftime("%H:%M"),
             "source": "tradingview TVC:UKOIL (delayed 15m)"}]

def eur():
    d = get("https://open.er-api.com/v6/latest/USD")
    r = d["rates"]
    egp = r["EGP"] / r["EUR"]
    upd = datetime.datetime.fromtimestamp(d["time_last_update_unix"], CAIRO)
    today = datetime.datetime.now(CAIRO).date()
    stamp = fmt_time(upd) if upd.date() == today else "%d/%d %s" % (upd.day, upd.month, fmt_time(upd))
    return {"label": "اليورو", "value": "%.2f ج" % egp, "time": "تحديث " + stamp,
            "source": "open.er-api.com (EUR/EGP)"}

def gold_world():
    g = get("https://api.gold-api.com/price/XAU")
    fx = get("https://open.er-api.com/v6/latest/USD")["rates"]["EGP"]
    gram24 = float(g["price"]) / 31.1035 * fx
    stamp = "تحديث " + datetime.datetime.now(CAIRO).strftime("%H:%M")
    return [{"label": "ذهب %s (عالمي)" % k, "value": "{:,.0f} ج".format(gram24 * f), "time": stamp,
             "source": "gold-api.com + er-api (world converted)"}
            for k, f in (("21", 0.875), ("24", 1.0))]

def usd_jsdelivr():
    d = get("https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/usd.json")
    return {"label": "الدولار", "value": "%.2f ج" % float(d["usd"]["egp"]),
            "time": "تحديث " + datetime.datetime.now(CAIRO).strftime("%H:%M"),
            "source": "fawazahmed0 currency-api"}

def weather_wttr():
    d = get("https://wttr.in/Kafr_El-Sheikh?format=j1")
    mx = int(d["weather"][0]["maxtempC"]); mn = int(d["weather"][0]["mintempC"])
    return {"label": "كفر الشيخ", "value": "%d° / %d°" % (mx, mn),
            "time": "تحديث " + datetime.datetime.now(CAIRO).strftime("%H:%M"),
            "source": "wttr.in"}

def egx():
    """Egyptian index closes from TradingView's public scanner (15-min delayed)."""
    body = json.dumps({"symbols": {"tickers": ["EGX:EGX30", "EGX:EGX70"]},
                       "columns": ["close", "change"]}).encode()
    req = urllib.request.Request("https://scanner.tradingview.com/egypt/scan", data=body,
                                 headers=dict(UA, **{"Content-Type": "application/json"}))
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.loads(r.read().decode())
    stamp = "تأخير 15 د • " + datetime.datetime.now(CAIRO).strftime("%H:%M")
    out = []
    for row in d.get("data", []):
        sym = row["s"].split(":")[-1]
        close, chg = row["d"][:2]
        out.append({"label": sym, "value": "{:,.0f} ({:+.2f}%)".format(close, chg),
                    "time": stamp, "source": "tradingview %s (delayed 15m)" % row["s"]})
    return out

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

def main():
    items = []
    gold = first_ok([("masrawy", gold_egypt), ("world", gold_world)], "gold")
    if gold:
        items.extend(gold)
    metals = first_ok([("gold-api", metals_world)], "metals")
    if metals:
        items.extend(metals)
    usd_r = first_ok([("cbe", usd_cbe), ("er-api", usd), ("jsdelivr", usd_jsdelivr)], "usd")
    if usd_r:
        items.append(usd_r)
    eur_r = first_ok([("er-api", eur)], "eur")
    if eur_r:
        items.append(eur_r)
    idx = first_ok([("tradingview", egx)], "egx")
    if idx:
        items.extend(idx)
    oil = first_ok([("tradingview", brent)], "brent")
    if oil:
        items.extend(oil)
    w = first_ok([("open-meteo", weather), ("wttr.in", weather_wttr)], "weather")
    if w:
        items.append(w)
    out = {"generated_at": datetime.datetime.now(CAIRO).isoformat(), "items": items}
    with open("/downloads/egynews/numbers.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False))

if __name__ == "__main__":
    main()
