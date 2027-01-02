#!/usr/bin/env python3
"""يدفع ملفات البيانات بس (data.enc.json + JSON) — من غير أي كود أو تغيير إصدار."""
import subprocess, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
# دمج ملفات القوائم المالية (PDF) من company.json في ir.json — ده الملف اللي التطبيق بيقرا منه
import json as _json
try:
    _co = _json.load(open(os.path.join(HERE, 'company.json'), encoding='utf-8')).get('companies') or {}
    _irp = os.path.join(HERE, 'ir.json')
    _ir = _json.load(open(_irp, encoding='utf-8'))
    _n = 0
    for _sym, _v in _co.items():
        _st = _v.get('statements') or []
        if not _st:
            continue
        _rec = _ir.setdefault('companies', {}).setdefault(_sym, {})
        _rec['stm'] = [{'date': x.get('date', ''), 'title': x.get('title', ''), 'url': x.get('url', '')} for x in _st][:6]
        _n += 1
    _json.dump(_ir, open(_irp, 'w', encoding='utf-8'), ensure_ascii=False)
    print('ir.json statements merged for', _n, 'companies', flush=True)
except Exception as _e:
    print('ir merge skipped:', _e, flush=True)

# «السوق النهاردة»: عدادات وأكثر حركة وقطاعات — بتتولد من fundamentals.json + القطاعات
try:
    subprocess.run(['python3', os.path.join(HERE, 'market_today.py')], check=False)
except Exception as _e:
    print('market_today skipped:', _e, flush=True)

# الدعوم/المقاومات/الوقف وأداء المؤشرات: بيتولّدوا كل ما ناشر ننشر (لو أقدم من ساعة)
try:
    import time as _t
    _sup = os.path.join(HERE, 'supports.json')
    if (not os.path.exists(_sup)) or (_t.time() - os.path.getmtime(_sup) > 3600):
        subprocess.run(['python3', os.path.join(HERE, 'supports_build.py')], check=False, timeout=120)
    _idx = os.path.join(HERE, 'index_perf.json')
    if (not os.path.exists(_idx)) or (_t.time() - os.path.getmtime(_idx) > 3600):
        subprocess.run(['python3', os.path.join(HERE, 'index_perf_build.py')], check=False, timeout=120)
    _ec = os.path.join(HERE, 'econ_calendar.json')
    if (not os.path.exists(_ec)) or (_t.time() - os.path.getmtime(_ec) > 3600):
        subprocess.run(['python3', os.path.join(HERE, 'calendar_build.py')], check=False, timeout=120)
    _de = os.path.join(HERE, 'day_events.json')
    if (not os.path.exists(_de)) or (_t.time() - os.path.getmtime(_de) > 900):
        subprocess.run(['python3', os.path.join(HERE, 'day_events.py')], check=False, timeout=120)
    _ca = os.path.join(HERE, 'corporate_actions.json')
    if (not os.path.exists(_ca)) or (_t.time() - os.path.getmtime(_ca) > 3600):
        subprocess.run(['python3', os.path.join(HERE, 'corporate_actions.py')], check=False, timeout=120)
    _ex = os.path.join(HERE, 'extras.json')
    if (not os.path.exists(_ex)) or (_t.time() - os.path.getmtime(_ex) > 1800):
        subprocess.run(['python3', os.path.join(HERE, 'mubasher_extras.py')], check=False, timeout=45)  # سقف صارم: ما يقفش النشر
    _eg = os.path.join(HERE, 'egy_calendar.json')
    if (not os.path.exists(_eg)) or (_t.time() - os.path.getmtime(_eg) > 86400):
        subprocess.run(['python3', os.path.join(HERE, 'egy_calendar.py')], check=False, timeout=120)
except Exception as _e:
    print('supports/index_perf skipped:', _e, flush=True)

# تنبيهات السعر: بتتفحص بعد تحديث market.json وبتتبعت push زي العاجل
try:
    subprocess.run(['python3', os.path.join(HERE, 'alerts_check.py')], check=False)
except Exception as _e:
    print('alerts_check skipped:', _e, flush=True)

# الباندل المشفّر ملك GitHub Actions بعد ٢٥/١٢ — الساندبوكس مابيبنيهوش ومابيدفعهوش
# كاتب واحد لكل ملف: news.json · numbers.json · fundamentals.json · الباندل المشفّر ملك GitHub Actions.
# الساندبوكس بيدفع اللي بيملكه بس.
ACTIONS_OWNED = {'data.enc.json', 'data2.enc.json', 'data3.enc.json', 'news.json', 'numbers.json',
                 'fundamentals.json', 'archive.json', 'highlights.json', 'digest.json'}
# (٢/١ — طلب الأب) egfixtures.json كاتبه الوحيد الوركفلو (خطوة «ماتشات الأندية المصرية»).
# كان الساندبوكس بيدفعه كمان، فنسخة أقدم كانت بتغطي على أحدث نسخة من الوركفلو.
DATA = ['curated.json',
        'weather.json', 'world.json', 'info.json', 'horoscope.json',
        'company.json', 'breaking.json', 'ir.json', 'market.json', 'alerts.json', 'supports.json', 'index_perf.json', 'econ_calendar.json', 'egy_calendar.json', 'day_events.json', 'corporate_actions.json', 'extras.json', 'books-ar.json', 'books-en.json', 'books-summaries-ar.json', 'books-summaries-en.json']
# حماية النشر: ممنوع ننشر company.json بعدد قوائم مالية أقل من اللي منشور على اللايف.
# لو الدورة طلعت ناقصة، نسيب النسخة القديمة زي ما هي لحد ما تكتمل.
def _stm_stats(doc):
    comps = doc.get('companies') or {}
    return (sum(1 for v in comps.values() if (v.get('statements') or [])),
            sum(len(v.get('statements') or []) for v in comps.values()))

try:
    import urllib.request as _u
    import time as _t
    _live = _json.loads(_u.urlopen('https://ehabammar56-arch.github.io/akhbar/company.json?t=%d' % int(_t.time()),
                                   timeout=12).read().decode('utf-8'))
    _lc, _li = _stm_stats(_live)
    _nc, _ni = _stm_stats(_json.load(open(os.path.join(HERE, 'company.json'), encoding='utf-8')))
    if _nc < _lc or _ni < _li:
        print('GUARD: company.json ناقص (قوائم %d شركة/%d بند مقابل %d/%d على اللايف) — مش هينشر' % (_nc, _ni, _lc, _li), flush=True)
        DATA = [f for f in DATA if f != 'company.json']
    else:
        print('guard ok: قوائم %d/%d (اللايف %d/%d)' % (_nc, _ni, _lc, _li), flush=True)
except Exception as _e:
    print('guard skipped:', _e, flush=True)

# BOOKS_GUARD: ممنوع ندفع نسخة كتب أصغر من اللي على الريبو.
# كان بيحصل إن نسخة محلية قديمة (79 كتاب) بتدفع فوق 111، فالشغل بيرجع لوحده.
_BOOKS = {'books-ar.json': 'books', 'books-en.json': 'books',
          'books-summaries-ar.json': 'summaries', 'books-summaries-en.json': 'summaries'}
try:
    import urllib.request as _bu, json as _bj, os as _bo
    _tok = open('/home/sandbox/.vault/github-token-akhbar-permanent-820244/password', encoding='utf-8').read().strip()
    for _f, _key in _BOOKS.items():
        _lp = _bo.path.join(HERE, _f)
        if not _bo.path.exists(_lp):
            continue
        _loc = len((_bj.load(open(_lp, encoding='utf-8')) or {}).get(_key) or {})
        try:
            _rq = _bu.Request('https://api.github.com/repos/ehabammar56-arch/akhbar/contents/%s?ref=main' % _f,
                              headers={'Authorization': 'Bearer ' + _tok, 'Accept': 'application/vnd.github.raw',
                                       'User-Agent': 'nabd'})
            _rem = len((_bj.loads(_bu.urlopen(_rq, timeout=15).read().decode('utf-8')) or {}).get(_key) or {})
        except Exception:
            continue
        if _loc < _rem:
            print('BOOKS_GUARD: %s محلي %d < ريبو %d — مش هينشر' % (_f, _loc, _rem), flush=True)
            DATA = [x for x in DATA if x != _f]
        else:
            print('books guard ok: %s %d (ريبو %d)' % (_f, _loc, _rem), flush=True)
except Exception as _be:
    print('books guard skipped:', _be, flush=True)

files = [f for f in DATA if os.path.exists(os.path.join(HERE, f))]

# دفع الملفات اللي اتغيرت بس: 31 ملف كل دورة كان بياخد 20-100 ثانية على الشبكة.
# بنقارن sha256 لكل ملف بآخر نسخة اتدفعت، والباقي بيتشال من الـcommit.
import hashlib as _h
_STATE = '/home/sandbox/nabd-private/pushstate.json'
try:
    _st = _json.load(open(_STATE, encoding='utf-8'))
except Exception:
    _st = {}
import urllib.request as _urq
import time as _tm
_TOK = open('/home/sandbox/.vault/github-token-akhbar-permanent-820244/password').read().strip()
_API = 'https://api.github.com/repos/ehabammar56-arch/akhbar'


def _remote_same(f):
    try:
        rq = _urq.Request(_API + '/contents/' + f + '?ref=main',
                          headers={'Authorization': 'Bearer ' + _TOK,
                                   'Accept': 'application/vnd.github.raw'})
        raw = _urq.urlopen(rq, timeout=20).read()
        return _h.sha256(raw).hexdigest() == _h.sha256(open(os.path.join(HERE, f), 'rb').read()).hexdigest()
    except Exception:
        return False


_changed = []
for _f in files:
    try:
        _dig = _h.sha256(open(os.path.join(HERE, _f), 'rb').read()).hexdigest()
    except Exception:
        _dig = None
    if _st.get(_f) != _dig:
        _changed.append((_f, _dig))
# حتى لو الـstate بيقول اتدفع، لازم نتأكد إن الريموت لسه فيه نسختنا —
# Actions ممكن تكتب فوق ملف دفعناه (حصل ٢٧/١٢ ٠٩:٤٤ مع company.json).
_already = set(f for f, _d in _changed)
for _f in files:
    if _f in _already:
        continue
    try:
        if not _remote_same(_f):
            _changed.append((_f, _h.sha256(open(os.path.join(HERE, _f), 'rb').read()).hexdigest()))
    except Exception:
        pass
if not _changed:
    print('no changes to push', flush=True)
    sys.exit(0)
files = [f for f, _d in _changed]
print('pushing %d/%d changed: %s' % (len(files), len(DATA), ' '.join(files)), flush=True)
# سباق الكتابة مع Actions: التشغيل اللي بدأ قبل الدفع بيكتب نسخته القديمة فوق نسختنا
# في خطوة الكوميت (حصل ٢٧/١٢ ٠٩:٤٤ — company.json رجع من ٠٩:٤٢ لـ٠٩:٢٨).
# الحل: (١) نستنى لحد ما مفيش تشغيل شغال، (٢) بعد الدفع نتأكد إن الريموت فيه نسختنا، ولو اتكتب فوقها نعيد الدفع.
def _busy():
    try:
        rq = _urq.Request(_API + '/actions/workflows/update.yml/runs?per_page=5',
                          headers={'Authorization': 'Bearer ' + _TOK, 'Accept': 'application/vnd.github+json'})
        d = _json.loads(_urq.urlopen(rq, timeout=20).read().decode())
        return [x['id'] for x in d.get('workflow_runs', []) if x.get('status') in ('in_progress', 'queued')]
    except Exception:
        return []


_wait = 0
while _busy() and _wait < 150:
    print('run in progress — waiting before push (%ds)' % _wait, flush=True)
    _tm.sleep(10)
    _wait += 10
r = None
for _attempt in range(1, 4):
    r = subprocess.run(['python3', '/downloads/push_repo.py'] + files)
    if r.returncode == 0:
        break
    print('push failed (attempt %d/3) — retry in 15s' % _attempt, flush=True)
    if _attempt < 3:
        _tm.sleep(15)
if r.returncode == 0:
    for _verify in range(1, 3):
        _tm.sleep(8)
        _bad = [f for f in files if not _remote_same(f)]
        if not _bad:
            print('push verified — الريموت فيه نسختنا', flush=True)
            break
        print('push overwritten by Actions (%s) — re-push %d' % (' '.join(_bad[:4]), _verify), flush=True)
        r = subprocess.run(['python3', '/downloads/push_repo.py'] + _bad)
if r.returncode == 0:
    try:
        for _f, _d in _changed:
            if _d:
                _st[_f] = _d
        os.makedirs(os.path.dirname(_STATE), exist_ok=True)
        _json.dump(_st, open(_STATE, 'w', encoding='utf-8'))
    except Exception as _e:
        print('pushstate save skipped:', _e, flush=True)
sys.exit(r.returncode)
