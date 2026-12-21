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

# تنبيهات السعر: بتتفحص بعد تحديث market.json وبتتبعت push زي العاجل
try:
    subprocess.run(['python3', os.path.join(HERE, 'alerts_check.py')], check=False)
except Exception as _e:
    print('alerts_check skipped:', _e, flush=True)

subprocess.run(['node', os.path.join(HERE, 'build_enc.js')], cwd=HERE, check=False)
DATA = ['data.enc.json', 'data2.enc.json', 'data3.enc.json', 'news.json', 'egfixtures.json', 'archive.json', 'highlights.json', 'digest.json', 'curated.json',
        'numbers.json', 'weather.json', 'world.json', 'fixtures.json', 'info.json', 'horoscope.json',
        'company.json', 'breaking.json', 'ir.json', 'market.json', 'alerts.json', 'books-ar.json', 'books-en.json', 'books-summaries-ar.json', 'books-summaries-en.json']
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

files = [f for f in DATA if os.path.exists(os.path.join(HERE, f))]
print('pushing data only:', ' '.join(files), flush=True)
r = subprocess.run(['python3', '/downloads/push_repo.py'] + files)
sys.exit(r.returncode)
