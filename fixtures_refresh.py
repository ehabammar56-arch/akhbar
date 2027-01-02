#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""(٢/١ — قرار الأب) fixtures.json بيتكتب من مكان واحد وبس، وبيتحقق إنه لليوم.

السبب: الملف كان بيرجع لنسخة أمس لأن أكتر من جوب بيكتبه، ولو المصدر فشل الملف
القديم بيفضل مكانه من غير ما حد يلاحظ.
الاستخدام: python3 fixtures_refresh.py [--check]
  --check : يطبع حالة الملف بس من غير كتابة (للمراجعة)
"""
import json, os, sys, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numbers as N

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "fixtures.json")
TODAY = datetime.datetime.now(N.CAIRO).strftime("%Y-%m-%d")


def read():
    try:
        return json.load(open(PATH, encoding="utf-8"))
    except Exception:
        return {}


def main():
    check = "--check" in sys.argv
    cur = read()
    if check:
        print("fixtures: date=%s matches=%d generated_at=%s" % (
            cur.get("date"), len(cur.get("matches") or []), cur.get("generated_at")))
        return 0
    fx = N.sport_fixtures() or []
    if not fx:
        # المصدر فشل: منكتبش نسخة أقدم فوق الجديدة، وبنقول الحقيقة
        print("fixtures_refresh: المصدر رجّع صفر ماتشات — الملف سايب زي ما هو (%s، %d ماتش)" % (
            cur.get("date"), len(cur.get("matches") or [])), file=sys.stderr)
        return 1
    doc = {"generated_at": datetime.datetime.now(N.CAIRO).isoformat(),
           "source": "365scores.com", "date": TODAY,
           "matches": [{"home": m["home"], "away": m["away"], "league": m["league"],
                        "time": m["time"], "eg": m["eg"]} for m in fx]}
    json.dump(doc, open(PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("fixtures_refresh: %d ماتش بتاريخ %s" % (len(fx), TODAY))
    return 0


if __name__ == "__main__":
    sys.exit(main())
