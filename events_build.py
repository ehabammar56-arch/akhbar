# -*- coding: utf-8 -*-
"""أحداث الشركات: تاريخ التوزيعات المنشورة من إفصاحات البورصة (عبر FoudaLens) لكل سهم.

كل ملف events/SYM.json: {"sym","src","at","rows":[{"ex":"7 أبريل 2026","pay":"9 أبريل 2026","v":"6.00"}], "note"}
مفيش أي رقم محسوب — التواريخ والقيم زي ما المصدر بينشرها.
"""
import json, os, re, sys, time, datetime

_HERE0 = os.path.dirname(os.path.abspath(__file__))
sys.path = [p for p in sys.path if p not in ('', _HERE0)]   # ملف requests.py المحلي بيغطي المكتبة
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "events")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}
ROW = re.compile(r"(\d{1,2} [^\s]+ \d{4}|\d{1,2}/\d{1,2}/\d{4})\s*(?:\*[^0-9]{0,30})?\s*(\d{1,2} [^\s]+ \d{4}|\d{1,2}/\d{1,2}/\d{4}|—)\s+—\s+([\d.]+)\s*ج")


def text(h):
    h = re.sub(r"<script.*?</script>", "", h, flags=re.S)
    h = re.sub(r"<style.*?</style>", "", h, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))


def fetch(sym):
    r = requests.get("https://foudalens.com/ar/stock/" + sym, headers=UA, timeout=20, allow_redirects=True)
    if r.status_code != 200:
        return None
    t = text(r.text)
    i = t.find("تاريخ توزيعات")
    if i < 0:
        return {"sym": sym, "src": "foudalens.com/ar/stock/" + sym, "rows": [], "note": "مفيش قسم توزيعات في الصفحة"}
    seg = t[i:i + 1600]
    rows = []
    for m in ROW.finditer(seg):
        rows.append({"ex": m.group(1).strip(), "pay": m.group(2).strip(), "v": m.group(3)})
        if len(rows) >= 12:
            break
    return {"sym": sym, "src": "foudalens.com/ar/stock/" + sym + " (من إفصاحات البورصة)",
            "at": datetime.datetime.now().isoformat(timespec="seconds"), "rows": rows,
            "note": "" if rows else "مفيش توزيعات منشورة"}


def main():
    lst = json.load(open(os.path.join(HERE, "stocks_list.json"), encoding="utf-8")).get("items") or []
    syms = [s.get("sym") for s in lst if s.get("sym")]
    os.makedirs(OUT, exist_ok=True)
    todo = [s for s in syms if not os.path.exists(os.path.join(OUT, s + ".json"))]
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 10 ** 6
    todo = todo[:limit]
    print("symbols", len(syms), "todo", len(todo), flush=True)
    ok = empty = fail = 0
    for sym in todo:
        try:
            d = fetch(sym)
            if not d:
                fail += 1
                continue
            json.dump(d, open(os.path.join(OUT, sym + ".json"), "w", encoding="utf-8"),
                      ensure_ascii=False, separators=(",", ":"))
            if d["rows"]:
                ok += 1
            else:
                empty += 1
        except Exception as e:
            fail += 1
    print("with_rows", ok, "empty", empty, "failed", fail, flush=True)


if __name__ == "__main__":
    main()
