#!/usr/bin/env python3
"""إشعارات نبض (مواصفات إيهاب ٣١/١٢ ٣:٢٢ص):
- عاجل/مهم من كل التابات → إشعار فورًا.
- ماتش قبل انطلاقه ٦٠ دقيقة (١٢٠ للماتشات الكبيرة)، وفيه الفريقين والبطولة والتوقيت بالقاهرة.
- مفيش تكرار: المفتاح رابط الخبر أو هوية الماتش.
- سقف يومي ٤٠، والعاجل مستثنى.
- سجل: .notify_log.jsonl — الوقت · النوع · العنوان · النتيجة.
"""
import json, os, sys, datetime, importlib.util, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, '.notify_log.jsonl')
SENT = os.path.join(HERE, '.notified.json')
DAILY_CAP = 40
IMPORTANT_MAX_AGE_MIN = 180
MATCH_LEAD_MIN = 60
MATCH_LEAD_BIG = 120
BIG_LEAGUES = ('كأس مصر', 'نهائي', 'دوري أبطال', 'كأس العالم', 'كأس الأمم')
BIG_TEAMS = ('الأهلي', 'الزمالك', 'منتخب مصر')


def _load(p, d):
    try:
        return json.load(open(p, encoding='utf-8'))
    except Exception:
        return d


def _now():
    return datetime.datetime.now().astimezone()


def _ps():
    spec = importlib.util.spec_from_file_location('ps', os.path.join(HERE, 'push_send.py'))
    m = importlib.util.module_from_spec(spec)
    old = sys.argv
    sys.argv = ['push_send.py']
    try:
        spec.loader.exec_module(m)
    except SystemExit:
        pass
    finally:
        sys.argv = old
    return m


def log_line(kind, title, result, reason='', url=''):
    rec = {'ts': _now().replace(microsecond=0).isoformat(), 'kind': kind,
           'title': (title or '')[:140], 'result': result, 'reason': reason, 'url': url}
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    return rec


def sent_today():
    n = 0
    today = _now().date().isoformat()
    for ln in _read_log():
        if ln.get('ts', '').startswith(today) and ln.get('result') == 'sent' and ln.get('kind') != 'breaking':
            n += 1
    return n


def _read_log():
    out = []
    try:
        with open(LOG, encoding='utf-8') as f:
            for ln in f:
                try:
                    out.append(json.loads(ln))
                except Exception:
                    pass
    except Exception:
        pass
    return out


def _key_ok(store, key):
    return key in store


def _mark(store, key):
    store[key] = _now().replace(microsecond=0).isoformat()
    if len(store) > 900:
        for k in sorted(store, key=lambda x: store[x])[:len(store) - 900]:
            store.pop(k, None)


def match_reminders(now):
    """(kind, key, title, body) للماتشات اللي فاضل لها وقت التنبيه."""
    doc = _load(os.path.join(HERE, 'egfixtures.json'), {})
    date = doc.get('date') or now.date().isoformat()
    out = []
    for m in (doc.get('all') or []) + (doc.get('today') or []):
        hm = (m.get('time') or '').strip()
        if not m.get('home') or not m.get('away') or not hm:
            continue
        if (m.get('state') or '').strip() not in ('لم تبدأ', '', None):
            continue
        try:
            hh, mm = [int(x) for x in hm.split(':')[:2]]
            kick = datetime.datetime.fromisoformat(date + 'T%02d:%02d:00' % (hh, mm)).astimezone()
        except Exception:
            continue
        mins = (kick - now).total_seconds() / 60.0
        big = any(k in (m.get('league') or '') for k in BIG_LEAGUES) or \
              any(k in (m.get('home') or '') or k in (m.get('away') or '') for k in BIG_TEAMS)
        lead = MATCH_LEAD_BIG if big else MATCH_LEAD_MIN
        if not (0 < mins <= lead):
            continue
        key = 'm:%s|%s|%s' % (date, m['home'], m['away'])
        title = 'بعد %d دقيقة: %s × %s' % (int(round(mins)), m['home'], m['away'])
        body = '%s · %s · انطلاق %s بتوقيت القاهرة' % (m.get('league') or 'ماتش', m.get('stadium') or 'الملعب مش معلن', hm)
        out.append(('ماتش', key, title, body, m))
    return out


def important_news(now, limit=3):
    news = _load(os.path.join(HERE, 'news.json'), {})
    top = news.get('top3') or {}
    urls = []
    for t in top.values() if isinstance(top, dict) else []:
        for u in (t or [])[:1]:
            if u:
                urls.append(u)
    out = []
    for it in (news.get('items') or []):
        if it.get('breaking'):
            continue          # العاجل لـpush_send
        u = it.get('url') or ''
        if u not in urls:
            continue
        try:
            age = (now - datetime.datetime.fromisoformat(it['published'])).total_seconds() / 60.0
        except Exception:
            age = 999
        if age > IMPORTANT_MAX_AGE_MIN:
            continue
        out.append(('مهم', 'u:' + u, it.get('title') or '', it, age))
    out.sort(key=lambda x: x[4])
    return out[:limit]


def main():
    now = _now()
    store = _load(SENT, {})
    ps = _ps()
    subs = ps.subs()
    if not subs:
        print('notify_hub: ran · مفيش اشتراكات · candidates 0 · breaking 0 · sent 0 · skipped 0 · held 0')
        return
    rows = []
    n_sent = sent_today()
    jobs = []
    _n_cand = 0
    for kind, key, title, body, m in match_reminders(now):
        jobs.append((kind, key, title, body, m.get('url') or ''))
    for kind, key, title, it, age in important_news(now):
        body = (it.get('khulasa') or it.get('summary') or '')[:180]
        jobs.append((kind, key, title, body, it.get('url') or ''))
    _n_cand = len(jobs)
    # (٣١/١٢ — قرار إيهاب) استثناءات + فاصل ٣٠ دقيقة + سقف ٦/يوم للإشعارات العادية
    try:
        import notify_policy as NP
    except Exception:
        NP = None
    if NP and NP.quiet_hours():
        for j in jobs:
            rows.append(log_line(j[0], j[2], 'held', 'ساعات هدوء (٢٣:٠٠–٠٧:٠٠) — هيتجمع لأول موعد بعد ٧ص', j[4]))
        print('notify_hub: hold — ساعات هدوء ٢٣:٠٠–٠٧:٠٠')
        jobs = []
    if NP:
        _kept = []
        for j in jobs:
            why = NP.blocked_reason(j[2])
            if why:
                rows.append(log_line(j[0], j[2], 'skipped', why, j[4]))
                continue
            _kept.append(j)
        jobs = _kept
        _ok, _why = NP.normal_send_allowed()
        if not _ok and jobs:
            for j in jobs:
                rows.append(log_line(j[0], j[2], 'held', _why, j[4]))
            jobs = []
            print('notify_hub: hold — %s' % _why)
    for kind, key, title, body, url in jobs:
        if _key_ok(store, key):
            rows.append(log_line(kind, title, 'skipped', 'اتبعت قبل كده', url))
            continue
        if n_sent >= DAILY_CAP:
            rows.append(log_line(kind, title, 'skipped', 'السقف اليومي %d' % DAILY_CAP, url))
            continue
        payload = {'title': title[:120], 'body': (body or '')[:200], 'url': url or './',
                   'tag': 'nabd-' + hashlib.sha1(key.encode('utf-8')).hexdigest()[:10]}
        ok = 0
        err = ''
        for s in subs:
            good, e = ps.send_one(s, payload)
            if good:
                ok += 1
            else:
                err = e
        if ok:
            _mark(store, key)
            n_sent += 1
            rows.append(log_line(kind, title, 'sent', '', url))
        else:
            rows.append(log_line(kind, title, 'failed', err, url))
    json.dump(store, open(SENT, 'w', encoding='utf-8'), ensure_ascii=False)
    # (٣١/١٢ — طلب الأب) أي بند عاجل لازم يسيب سطر في اللوج. السكوت التام = عطل مش قرار.
    _brk = []
    try:
        _d = json.load(open(os.path.join(HERE, 'news.json'), encoding='utf-8'))
        _brk = [i for i in (_d.get('items') or []) if i.get('breaking') and i.get('url')]
        _logged = {(r.get('url') or '') for r in _read_log()}
        for _b in _brk:
            _u = _b.get('url') or ''
            if _u in _logged:
                continue
            rows.append(log_line('عاجل', _b.get('title') or '', 'seen',
                                 'مسجّل هنا — إرسال العاجل من push_send', _u))
    except Exception as _e:
        print('notify_hub breaking log skip', _e)
    _sent = sum(1 for r in rows if r.get('result') == 'sent')
    _skip = sum(1 for r in rows if r.get('result') == 'skipped')
    _held = sum(1 for r in rows if r.get('result') == 'held')
    print('notify_hub: ran · candidates %d · breaking %d · sent %d · skipped %d · held %d'
          % (_n_cand + _sent + _skip + _held, len(_brk), _sent, _skip, _held))
    if rows:
        for r in rows:
            print('%-8s %-7s %-4s %s' % (r['ts'][11:16], r['kind'], r['result'], r['title'][:60]))
    else:
        print('notify_hub: مفيش جديد (%d/%d النهاردة)' % (n_sent, DAILY_CAP))


if __name__ == '__main__':
    main()


# (٣١/١٢) تعويض مواعيد الإشعارات المجدولة: بيتنفذ مع كل دورة (كل ١٥ دقيقة)
def _daily_catchup():
    import subprocess, sys as _s, os as _o
    try:
        subprocess.call([_s.executable, _o.path.join(_o.path.dirname(_o.path.abspath(__file__)), 'daily_catchup.py')],
                        timeout=120)
    except Exception as e:
        print('daily_catchup skip', str(e)[:60])


if __name__ == '__main__':
    try:
        _daily_catchup()
    except Exception:
        pass
