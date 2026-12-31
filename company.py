#!/usr/bin/env python3
"""إفصاحات الشركات المقيدة من مباشر (مصدر رسمي) — تتخزن JSON وقت البناء، مش سحب لحظي من المتصفح.

- سقف زمني صارم لكل طلب (thread + cap) عشان الدورة متتعلقش.
- مهلة كاملة للدورة: بعد 95 ثانية بيبطّل يبدأ شركات جديدة ويحفظ اللي اتجمع.
- حفظ جزئي كل 5 شركات، فاللي اتجمع مبيضيعش لو الدورة اتقطعت.
"""
import json, os, time, sys, re, urllib.request, urllib.error, datetime
from threading import Thread
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

CAIRO = ZoneInfo("Africa/Cairo")
BASE = "https://www.mubasher.info/api/v1/tadawuly"
HERE = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1",
      "Accept": "application/json", "Origin": "https://www.mubasher.info", "Referer": "https://www.mubasher.info/"}

PREV_PATH = "/downloads/egynews/company.json"
CYCLE_BUDGET = 70.0      # ثانية — بعدها مبيبدأش شركة جديدة
REQ_CAP = 12.0            # سقف لكل طلب
BATCH = 35
SAVE_EVERY = 5


def _hard(fn, cap=REQ_CAP):
    """يشغّل النداء في ثريد ويقطع عليه بعد cap ثانية (urllib timeout لوحده مش كفاية)."""
    box = {}

    def run():
        try:
            box["v"] = fn()
        except Exception as e:  # noqa: BLE001
            box["e"] = e

    t = Thread(target=run, daemon=True)
    t.start()
    t.join(cap)
    if t.is_alive():
        raise TimeoutError("request exceeded %.0fs" % cap)
    if "e" in box:
        raise box["e"]
    return box["v"]


def call(url, tok=None, data=None, cap=REQ_CAP):
    def _do():
        h = dict(UA)
        if tok:
            # (٣١/١٢) المصدر غيّر الهيدر: بقى بيقرأ التوكن من `token` مش من Bearer.
            # الـBearer بقى بيرجّع 403 Invalid Token — ده اللي أوقف التحديث من ١٦:١٢.
            h["token"] = tok
        if data is not None:
            h["Content-Type"] = "application/json"
            req = urllib.request.Request(url, data=json.dumps(data).encode(), headers=h, method="POST")
        else:
            req = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(req, timeout=cap) as r:
            return json.loads(r.read().decode())
    return _hard(_do, cap)


def _load_prev():
    try:
        return json.load(open(PREV_PATH, encoding="utf-8")).get("companies") or {}
    except Exception:
        return {}


def _save(new):
    """دمج مع الموجود على القرص وكتابة آمنة (tmp ثم replace).

    قاعدة الحماية: ممنوع دورة تفشل فيها قائمة/إفصاحات تمسح اللي كان محفوظ.
    لو الدورة مردّتش قوائم (فشل طلب أو خلص الوقت) بنسيب قوائم الشركة القديمة زي ما هي.
    """
    merged = _load_prev()
    for sym, v in new.items():
        v = dict(v)
        prev = merged.get(sym) or {}
        st = v.get("statements")
        prev_st = prev.get("statements") or []
        if st is None or (not st and prev_st):
            v["statements"] = prev_st
            if prev.get("statements_at"):
                v["statements_at"] = prev["statements_at"]
            if not prev_st:
                v.pop("statements_at", None)
        else:
            v["statements_at"] = datetime.datetime.now(CAIRO).isoformat()
        if not (v.get("disclosures") or []) and (prev.get("disclosures") or []):
            v["disclosures"] = prev["disclosures"]
        merged[sym] = v
    doc = {"generated_at": datetime.datetime.now(CAIRO).isoformat(),
           "source": "mubasher.info (إفصاحات الشركات المقيدة — البورصة المصرية)",
           "companies": merged}
    tmp = PREV_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    os.replace(tmp, PREV_PATH)
    return len(merged)


def main():
    t0 = time.time()
    deadline = t0 + CYCLE_BUDGET
    allsyms = [i["sym"] for i in json.load(open("/downloads/egynews/stocks_list.json", encoding="utf-8"))["items"]]
    # رموز اتأكد إن الـAPI مش عنده بروفايل ليها (شطب/إيقاف) — بتتشال من الدورة بدل ما تحجز مكان شركة حقيقية
    km_path = os.path.join(HERE, ".missing_symbols.json")
    try:
        km = set(json.load(open(km_path, encoding="utf-8")))
    except Exception:
        km = set()
    n_km = len([x for x in allsyms if x in km])
    allsyms = [x for x in allsyms if x not in km]
    if n_km:
        print("skip %d رمز مالوش بروفايل" % n_km, file=sys.stderr)
    n_all = max(1, len(allsyms))
    cur_path = "/home/sandbox/.vault/company_cursor"
    try:
        off = int(open(cur_path).read().strip())
    except Exception:
        off = 0
    off = off % n_all
    syms = (allsyms + allsyms)[off:off + BATCH]
    try:
        open(cur_path, "w").write(str((off + BATCH) % n_all))
    except Exception:
        pass

    # (٣١/١٢) الـAPI بيرمي 403 على تسجيل الدخول لما يزعّل — بنعيد ٣ مرات
    # وبعدها بنخرج من غير ما نلمس company.json (النسخة القديمة تفضل على اللايف).
    tok = None
    for _try in range(3):
        try:
            tok = call(BASE + "/auth/tadawuly/guest-login", data={})["data"]["token"]
            break
        except Exception as _e:
            print("company login fail %d: %s" % (_try + 1, str(_e)[:60]), file=sys.stderr)
            time.sleep(6 + _try * 6)
    if not tok:
        print("company: الدخول محجوب (403) — company.json القديم بيفضل مكانه", file=sys.stderr)
        return 2
    prof = None
    for _try in range(3):
        try:
            prof = call(BASE + "/lookup/companyProfiles?page=0&size=500", tok)["data"]
            break
        except Exception as _e:
            print("company profiles fail %d: %s" % (_try + 1, str(_e)[:60]), file=sys.stderr)
            time.sleep(6 + _try * 6)
    if not prof:
        print("company: قائمة الشركات محجوبة (403) — company.json القديم بيفضل مكانه", file=sys.stderr)
        return 2
    by_sym = {p["symbol"]: p for p in prof if p.get("symbol")}
    out, missing, fails, timeouts, done = {}, 0, 0, 0, 0

    def one(s, _map=None, _force=False):
        if not _force and time.time() > deadline:
            return s, None, "deadline"
        p = (_map or by_sym).get(s)
        if not p:
            return s, None, "missing"
        cid = p["id"]
        rows = None
        last = None
        for attempt in range(2):
            try:
                d = call(BASE + "/companyProfiles/%d/disclosures?size=6&page=0&periodId=1&subCategoryId=1" % cid, tok)
                rows = (d.get("data") or {}).get("content") or []
                break
            except Exception as e:  # noqa: BLE001
                last = str(e)[:60]
                if isinstance(e, TimeoutError):
                    return s, None, "timeout"
                time.sleep(1.0 * (attempt + 1))
        if rows is None:
            return s, None, last or "fail"
        items = []
        for r in rows:
            t = (r.get("reportTitle") or "").strip()
            if not t:
                continue
            items.append({"date": r.get("date") or "", "title": t,
                          "cat": (r.get("subCategory") or "").strip(),
                          "url": r.get("file") or ""})
        # None = الدورة دي مردّتش قوائم (فشل أو خلص الوقت) → نحتفظ بالقديم في _save
        stmts = None
        if time.time() < deadline:
            try:
                d2 = call(BASE + "/companyProfiles/%d/disclosures?size=6&page=0&periodId=1&subCategoryId=2" % cid, tok)
                rows2 = (d2.get("data") or {}).get("content") or []
                stmts = []
                for r in rows2:
                    t = (r.get("reportTitle") or "").strip()
                    u = (r.get("file") or "").strip()
                    if not t or not u:
                        continue
                    if not re.search(r"financial|قوائم|قائمة", t, re.I):
                        continue
                    stmts.append({"date": r.get("date") or "", "title": t, "url": u})
            except Exception:
                stmts = None
        return s, {"name": p.get("companyName") or "", "id": cid,
                   "disclosures": items, "statements": stmts}, None

    missing_syms = []
    with ThreadPoolExecutor(max_workers=3) as ex:
        for s, val, err in ex.map(one, syms):
            if err == "missing":
                missing += 1
                missing_syms.append(s)
            elif err == "deadline":
                pass
            elif err == "timeout":
                timeouts += 1
            elif err:
                fails += 1
            elif val and val["disclosures"]:
                out[s] = val
            done += 1
            if done % SAVE_EVERY == 0 and out:
                _save(out)

    # محاولة تانية: الـlookup بيرجع قايمة بروفايلات ناقصة أحيانًا — نعيد القراءة بعد وقفة قصيرة
    missing2 = 0
    if missing_syms:
        merged = dict(by_sym)
        left_syms = list(missing_syms)
        for rnd in range(3):
            if not left_syms or time.time() - t0 > 95:
                break
            time.sleep(6)
            try:
                prof2 = call(BASE + "/lookup/companyProfiles?page=0&size=500", tok)["data"]
                by2 = {p["symbol"]: p for p in prof2 if p.get("symbol")}
            except Exception:
                by2 = {}
            merged.update(by2)
            retry = [x for x in left_syms if x in merged]
            print("retry %d: missing %d/%d (profiles %d -> %d)" %
                  (rnd + 1, len(retry), len(left_syms), len(by_sym), len(merged)), file=sys.stderr)
            if retry:
                with ThreadPoolExecutor(max_workers=3) as ex:
                    for s2, val, err in ex.map(lambda x: one(x, merged, True), retry):
                        if val and val.get("disclosures"):
                            out[s2] = val
            left_syms = [x for x in left_syms if x not in out]
        missing2 = len(left_syms)
        gone = [x for x in left_syms if x not in merged]
        if gone:
            try:
                try:
                    cur = set(json.load(open(km_path, encoding="utf-8")))
                except Exception:
                    cur = set()
                cur.update(gone)
                json.dump(sorted(cur), open(km_path, "w", encoding="utf-8"), ensure_ascii=False)
            except Exception:
                pass
        if missing2:
            left = sorted(x for x in missing_syms if x not in out)
            try:
                with open(os.path.join(HERE, ".findings.txt"), "a", encoding="utf-8") as f:
                    f.write("[%s] company.py: missing=%d بعد المحاولتين — فضلوا على بياناتهم القديمة: %s\n" %
                            (datetime.datetime.now(CAIRO).strftime("%Y-%m-%d %H:%M"), missing2, ",".join(left[:40])))
            except Exception:
                pass

    total = _save(out)
    print("company.json %d companies, %d disclosures, missing=%d missing_after_retry=%d fails=%d timeouts=%d batch=%d/%.0fs" %
          (total, sum(len(v["disclosures"]) for v in _load_prev().values()),
           missing, missing2, fails, timeouts, len(syms), time.time() - t0), file=sys.stderr)


if __name__ == "__main__":
    main()
