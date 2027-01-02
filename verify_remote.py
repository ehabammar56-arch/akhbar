#!/usr/bin/env python3
"""يتأكد إن الملفات المهمة على الريبو مطابقة للمحلي، ولو اترجعت (الوركفلو بيكومّت نسخة قديمة) يرفعها تاني.

السبب: update.yml بيعمل git reset --soft ويكومّت الـindex كله من نسخة الشيك أوت،
فأي ملف اتغير بعد ما الـrun بدأ بيرجع لنسخته القديمة.
"""
import base64, hashlib, os, sys, time
import requests

TOK = open('/home/sandbox/.vault/github-token-akhbar-permanent-820244/password').read().strip()
H = {'Authorization': 'Bearer ' + TOK, 'Accept': 'application/vnd.github+json'}
API = 'https://api.github.com'; O = 'ehabammar56-arch'; R = 'akhbar'; SRC = '/downloads/egynews'

CRIT = ['index.html', 'app.js', 'sw.js', 'books-ar.json', 'books-en.json',
        'books-summaries-ar.json', 'books-summaries-en.json', 'push_data.py', 'verify_remote.py',
        # (٢/١) ملفات البايبلاين: الوركفلو بيرجّعها لنسخته القديمة كتير، وكانت بتضيع
        'update.py', 'final_fix.py', 'details.py']

def local(name):
    p = os.path.join(SRC, name)
    return open(p, 'rb').read() if os.path.exists(p) else None

def remote(name):
    r = requests.get(f'{API}/repos/{O}/{R}/contents/{name}', headers={**H, 'Accept': 'application/vnd.github.raw'},
                     params={'ref': 'main'}, timeout=30)
    return r.content if r.status_code == 200 else None

def push(name, data):
    url = f'{API}/repos/{O}/{R}/contents/{name}'
    g = requests.get(url, headers=H, timeout=30)
    sha = g.json().get('sha') if g.status_code == 200 else None
    body = {'message': f'verify re-push {name}', 'content': base64.b64encode(data).decode(), 'branch': 'main'}
    if sha:
        body['sha'] = sha
    return requests.put(url, headers=H, json=body, timeout=60)

files = CRIT + [f for f in os.listdir(SRC) if f.startswith(('app.', 'styles.')) and f.endswith(('.js', '.css'))]

# (٢/١ — قرار الأب) fixtures.json: لازم يكون بتاريخ النهاردة. لو الريبو رجّع نسخة أمس
# والمحلي لليوم، بنرفعه — ده اللي كان بيخلي الصندوق يوري ماتشات امبارح.
try:
    import json as _j, datetime as _dt
    _today = _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=2))).strftime('%Y-%m-%d')
    _loc = _j.loads(local('fixtures.json').decode('utf-8'))
    if _loc.get('date') == _today:
        _rem_raw = remote('fixtures.json')
        _rem = _j.loads(_rem_raw.decode('utf-8')) if _rem_raw else {}
        if _rem.get('date') != _today:
            res = push('fixtures.json', local('fixtures.json'))
            print('verify_remote: fixtures.json على الريبو بتاريخ %s — رفعته بتاريخ %s (%d ماتش)' % (
                _rem.get('date'), _today, len(_loc.get('matches') or [])), flush=True)
except Exception as _e:
    print('verify_remote: fixtures check skip %s' % str(_e)[:60], flush=True)
bad = []
for name in files:
    l = local(name)
    if l is None:
        continue
    r = remote(name)
    if r is None or hashlib.sha256(r).hexdigest() != hashlib.sha256(l).hexdigest():
        bad.append(name)

if not bad:
    print('verify_remote: تمام — كل الملفات مطابقة')
    sys.exit(0)

print('verify_remote: %d ملف اترجع على الريبو: %s' % (len(bad), ', '.join(bad)), flush=True)
for name in bad:
    for i in range(1, 4):
        res = push(name, local(name))
        if res.status_code < 300:
            print('  رجّعت', name, 'محاولة', i)
            break
        print('  فشل', name, res.status_code, res.json().get('message'))
        time.sleep(6)
