# -*- coding: utf-8 -*-
"""تنبيهات السعر على السيرفر: بتتفحص في دورة الأرقام وبتتبعت web push زي العاجل.

alerts.json: {"alerts":[{"id","sym","dir":"above|below","price","created","lastSent","active","note"}]}
- التنبيه بيتشال بعد ما يتبعت (مرة واحدة).
- حماية: أقصى تنبيه واحد لكل سهم كل ٣٠ دقيقة.
- --dry: يطبع اللي هيتبعت من غير ما يبعت حاجة.
"""
import json, os, sys, time, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
GAP_MS = 30 * 60 * 1000


def load(name, default):
    try:
        return json.load(open(os.path.join(HERE, name), encoding="utf-8"))
    except Exception:
        return default


def save_alerts(doc):
    json.dump(doc, open(os.path.join(HERE, "alerts.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def main():
    dry = "--dry" in sys.argv
    doc = load("alerts.json", {"alerts": []})
    alerts = doc.get("alerts") or []
    if not alerts:
        print("no alerts")
        return
    market = load("market.json", {})
    changes = market.get("changes") or {}
    names = {}
    for s in (load("stocks_list.json", {}).get("items") or []):
        if s.get("sym"):
            names[s["sym"]] = s.get("name_ar") or s.get("sym")
    now = int(time.time() * 1000)
    fired, keep = [], []
    for a in alerts:
        if not a.get("active", True):
            keep.append(a)
            continue
        m = changes.get(a.get("sym"))
        if not m or m.get("close") is None:
            keep.append(a)
            continue
        close = m["close"]
        crossed = close >= a["price"] if a.get("dir") == "above" else close <= a["price"]
        if not crossed:
            keep.append(a)
            continue
        if a.get("lastSent") and (now - a["lastSent"]) < GAP_MS:
            keep.append(a)
            continue
        nm = names.get(a["sym"], a["sym"])
        body = "%s %s ج %s %s ج" % (nm, "{:,.2f}".format(close),
                                    "فوق" if a.get("dir") == "above" else "تحت",
                                    "{:,.2f}".format(a["price"]))
        fired.append((a, nm, close, body))
        a["lastSent"] = now
        a["active"] = False
        a["sentAt"] = datetime.datetime.now().isoformat(timespec="seconds")
        keep.append(a)
    if not fired:
        print("nothing crossed")
        save_alerts({"alerts": keep})
        return
    for a, nm, close, body in fired:
        print(("DRY " if dry else "PUSH ") + a["sym"] + " | " + body)
    if not dry:
        try:
            sys.path = [p for p in sys.path if p not in ("", HERE)]
            import importlib.util
            spec = importlib.util.spec_from_file_location("ps", os.path.join(HERE, "push_send.py"))
            ps = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(ps)
            for a, nm, close, body in fired:
                ps.broadcast({"title": "نبض — تنبيه سعر", "body": body, "url": "./?tab=stocks",
                              "tag": "nabd-price-" + a["sym"]})
        except Exception as e:
            print("push failed:", e)
            for a, nm, close, body in fired:
                a["active"] = True
                a["lastSent"] = 0
    save_alerts({"alerts": keep})
    print("alerts left", len(keep))


if __name__ == "__main__":
    main()
