#!/usr/bin/env python3
"""بيانات أساسية لأسهم EGX من TradingView scanner. أي حقل مش موجود يبقى null (والمتصفح بيكتب «غير متاح»)."""
import json, urllib.request, datetime, zoneinfo, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CAIRO = zoneinfo.ZoneInfo("Africa/Cairo")
UA = {"User-Agent": "Mozilla/5.0 (compatible; Nabd/1.0)", "Content-Type": "application/json"}
COLS = ["close", "change", "market_cap_basic", "price_earnings_ttm", "earnings_per_share_basic_ttm",
        "total_shares_outstanding", "price_52_week_high", "price_52_week_low", "volume",
        "high", "low", "Value.Traded", "beta_1_year", "dividends_yield", "dividend_yield_recent", "average_volume_10d_calc"]

def scan(symbols):
    body = json.dumps({"symbols": {"tickers": symbols}, "columns": COLS}).encode()
    req = urllib.request.Request("https://scanner.tradingview.com/egypt/scan", data=body, headers=UA)
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode())

def main():
    stocks = json.load(open(os.path.join(HERE, "stocks_list.json"), encoding="utf-8"))
    items = stocks["items"] if isinstance(stocks, dict) else stocks
    syms = [s["sym"] for s in items if s.get("sym")]
    out = {}
    now = datetime.datetime.now(CAIRO).isoformat()
    for i in range(0, len(syms), 60):
        chunk = ["EGX:" + s for s in syms[i:i + 60]]
        try:
            d = scan(chunk)
        except Exception as e:
            print("chunk fail", i, e, file=sys.stderr)
            continue
        for row in d.get("data", []):
            sym = row["s"].split(":")[-1]
            vals = row["d"]
            out[sym] = dict(zip(COLS, vals))
            out[sym]["ts"] = now
    payload = {"generated_at": now, "source": "tradingview.com scanner (EGX, delayed 15m)",
               "columns": COLS, "items": out}
    json.dump(payload, open(os.path.join(HERE, "fundamentals.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    have = sum(1 for v in out.values() if v.get("market_cap_basic"))
    print("symbols", len(out), "with market cap", have)

if __name__ == "__main__":
    main()
