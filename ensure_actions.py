#!/usr/bin/env python3
"""حارس جدولة: لو news.json أو numbers.json على اللايف أقدم من ٣٥ دقيقة، بنشغّل وركفلو Actions بنفسنا
(workflow_dispatch) بدل ما نستنى جدولة GitHub اللي بتتأخر أو بتتشال وقت الزحمة.
بيشتغل من الوايكات — مش محتاج تدخل يدوي."""
import json, os, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "https://ehabammar56-arch.github.io/akhbar/"
REPO = "ehabammar56-arch/akhbar"
WF = "update.yml"
TOKEN_PATH = "/home/sandbox/.vault/github-token-akhbar-permanent-820244/password"
MAX_AGE_MIN = 35
# جلسة البورصة المصرية: الأحد-الخميس 10:00-14:30 القاهرة.
# جوه الجلسة: الأرقام 8 دقايق والأخبار 45. برّه الجلسة: الأرقام 38 والأخبار 60.
SESSION_NUM_MIN = 8.0
# (٣١/١٢ — طلب الأب) سقف عمر الأخبار ١٥ دقيقة: بنعمل dispatch عند ١١ دقيقة
# عشان الـrun (٤–٥ دقايق) يخلص قبل السقف. برّه الجلسة ١٤ دقيقة.
SESSION_NEWS_MIN = 7.0
OFF_NUM_MIN = 38.0
OFF_NEWS_MIN = 7.0   # (٣١/١٢) نفس السقف برّه الجلسة — الـ١٥ دقيقة حد نهائي مش جلسة


def _get(url, tok=None, timeout=20):
    h = {"User-Agent": "nabd-guard", "Accept": "application/vnd.github+json"}
    if tok:
        h["Authorization"] = "Bearer " + tok
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _age_min(name):
    """عمر الملف: نأخد أحدث نسخة نعرفها — اللايف (بكذا محاولة، لأن كاش GitHub بيخدم نسخة قديمة)
    أو النسخة المحلية لو أحدث. قبل كده كان بيقرأ نسخة كاش عمرها ساعة ويطلق تشغيل زيادة."""
    import datetime, os, random
    stamps = []
    for _i in range(3):
        try:
            d = _get(BASE + name + "?z=" + str(random.randint(1, 10 ** 9)))
            g = d.get("generated_at")
            if g:
                stamps.append(datetime.datetime.fromisoformat(g))
        except Exception as e:
            print("age fail", name, str(e)[:50])
        if stamps and (datetime.datetime.now(datetime.timezone.utc) - max(stamps)).total_seconds() / 60.0 < 35:
            break
    try:
        local = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), name), encoding="utf-8"))
        if local.get("generated_at"):
            stamps.append(datetime.datetime.fromisoformat(local["generated_at"]))
    except Exception:
        pass
    if not stamps:
        return None
    return (datetime.datetime.now(datetime.timezone.utc) - max(stamps)).total_seconds() / 60.0


def _runs(tok):
    try:
        d = _get("https://api.github.com/repos/%s/actions/workflows/%s/runs?per_page=5" % (REPO, WF), tok)
        return d.get("workflow_runs") or []
    except Exception as e:
        print("runs fail", str(e)[:60])
        return []


def _last_ok_min(runs):
    """عمر آخر تشغيل ناجح بالدقايق — ده المقياس الحقيقي لتحديث المحتوى.
    الملف المحلي ممكن يتكتب من tick بدون Actions، فـgenerated_at لوحده بيخفي وقفة الجوب."""
    import datetime as _dt
    for r in runs:
        if r.get("conclusion") == "success" and r.get("updated_at"):
            t = _dt.datetime.fromisoformat(r["updated_at"].replace("Z", "+00:00"))
            return (_dt.datetime.now(_dt.timezone.utc) - t).total_seconds() / 60.0
    return None


def _log(line):
    import datetime as _dt
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".dispatch_log.txt"),
                  "a", encoding="utf-8") as f:
            f.write("[%s] %s\n" % (_dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S"), line))
    except Exception:
        pass


def _sandbox_primary():
    """(٣٠/١٢ — قرار الأب) لو ٣ runs معلّقة في نفس اليوم، الـdispatch بيقف والساندبوكس هو المصدر."""
    import datetime as _d
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".sandbox_primary")
    try:
        day = open(p, encoding="utf-8").read().strip()
    except Exception:
        return False
    return day == _d.datetime.now().astimezone().strftime("%Y-%m-%d")


EG_MAX_MIN = 30.0


def _eg_guard():
    """(٣١/١٢ — طلب الأب) egfixtures.json مش بيتعمل في الوركفلوه خالص — بيتعمل بس جوه
    publish_all.py، وده مش من خطوات update.yml. فبرّه دورات النشر بيفضل واقف ساعات.
    الحاجز: لو عدّى ٣٠ دقيقة، بنبنيه هنا وبننشره، وبنكتب WARN."""
    import subprocess
    try:
        a = _age_min("egfixtures.json")
    except Exception as e:
        print("eg guard fail", str(e)[:60])
        return
    # (١/١) كمان: لو تاريخ الملف مش النهاردة (توقيت القاهرة) → إعادة بناء فورًا
    _stale_day = False
    try:
        import datetime as _d
        from zoneinfo import ZoneInfo as _ZI
        _today = _d.datetime.now(_ZI("Africa/Cairo")).date().isoformat()
        _doc = json.load(open(os.path.join(HERE, "egfixtures.json"), encoding="utf-8"))
        if (_doc.get("date") or "") != _today:
            _stale_day = True
            print("WARN egfixtures تاريخه %s مش النهاردة (%s)" % (_doc.get("date"), _today), flush=True)
    except Exception:
        pass
    if not _stale_day and (a is None or a <= EG_MAX_MIN):
        return
    print("WARN egfixtures عمره %.0f دقيقة (>%.0f) — إعادة بناء ونشر" % (a, EG_MAX_MIN), flush=True)
    _log("WARN EG_STALE %.0f min — rebuild" % a)
    try:
        rc = subprocess.call([sys.executable, os.path.join(HERE, "egfixtures.py")],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=100)
        print("egfixtures rebuild rc=%d" % rc, flush=True)
        if rc == 0:
            _rc2 = subprocess.call([sys.executable, os.path.join(HERE, "push_data.py")], timeout=115)
            print("egfixtures push rc=%d" % _rc2, flush=True)
    except Exception as e:
        print("eg rebuild fail", str(e)[:80])


def main():
    tok = None
    try:
        tok = open(TOKEN_PATH).read().strip()
    except Exception:
        print("no token — skip dispatch")
        return 0
    try:
        _eg_guard()
    except Exception as _e:
        print("eg guard skip", str(_e)[:60])
    if _sandbox_primary() and "--force" not in sys.argv:
        print("guard: الساندبوكس هو المصدر النهاردة (٣ runs معلّقة) — مفيش dispatch")
        return 0
    import datetime as _dt
    try:
        from zoneinfo import ZoneInfo as _ZI
        _now = _dt.datetime.now(_ZI("Africa/Cairo"))
    except Exception:
        _now = _dt.datetime.now()
    _dow = _now.isoweekday()          # 7=الأحد · 1..4 = الاثنين–الخميس
    _mins = _now.hour * 60 + _now.minute
    _market = (_dow in (1, 2, 3, 4, 7)) and (10 * 60 <= _mins <= 14 * 60 + 30)
    _num_limit = SESSION_NUM_MIN if _market else OFF_NUM_MIN
    _news_limit = SESSION_NEWS_MIN if _market else OFF_NEWS_MIN
    print("session: %s (%s) | limits numbers %.0f · news %.0f" %
          ("in-session 10:00-14:30" if _market else "off-session",
           _now.strftime("%a %H:%M"), _num_limit, _news_limit))

    runs = _runs(tok)
    run_age = _last_ok_min(runs)
    ages = {n: _age_min(n) for n in ("news.json", "numbers.json")}
    reasons = []
    if run_age is not None and run_age > _news_limit:
        reasons.append("آخر تشغيل ناجح عمره %.0f دقيقة" % run_age)
    for n, a in ages.items():
        _lim = _num_limit if n.startswith("numbers") else _news_limit
        if a is not None and a > _lim:
            reasons.append("%s عمره %.0f دقيقة (العتبة %.0f)" % (n, a, _lim))
    print("ages:", {k: (round(v, 1) if v is not None else None) for k, v in ages.items()},
          "| last_ok:", (round(run_age, 1) if run_age is not None else None))
    if not reasons and "--force" not in sys.argv:
        print("guard: fresh — no dispatch")
        return 0
    if not reasons:
        reasons = ["--force"]
    for r in runs[:3]:
        if r.get("status") in ("in_progress", "queued"):
            print("guard: run %s already %s — no dispatch" % (r.get("id"), r.get("status")))
            _log("skip — run %s %s | %s" % (r.get("id"), r.get("status"), "; ".join(reasons)))
            return 0
    body = json.dumps({"ref": "main"}).encode()
    req = urllib.request.Request(
        "https://api.github.com/repos/%s/actions/workflows/%s/dispatches" % (REPO, WF),
        data=body, method="POST",
        headers={"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json",
                 "Content-Type": "application/json", "User-Agent": "nabd-guard"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            code = r.status
    except Exception as e:
        print("guard: dispatch failed:", str(e)[:80])
        _log("dispatch FAILED: %s | %s" % (str(e)[:60], "; ".join(reasons)))
        return 1
    print("guard: dispatched (%d) — %s" % (code, "; ".join(reasons)))
    _log("dispatch %d — %s" % (code, "; ".join(reasons)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
