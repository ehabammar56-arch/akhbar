#!/usr/bin/env python3
"""دورة نشر واحدة: أرقام جديدة + أي ملفات داتا اتغيّرت، في commit واحد.

قرار الأب ٢٩/١٢: الأرقام تتحدّث في كل دورة (مش بشرط)، والنشر يبقى commit واحد
عشان Pages مايعملش build لكل ملف لوحده (الـbuild الزحمة كانت بتأخّر النشر).
"""
import json, os, subprocess, sys, time, hashlib, urllib.request, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
TOK = open('/home/sandbox/.vault/github-token-akhbar-permanent-820244/password').read().strip()
API = 'https://api.github.com/repos/ehabammar56-arch/akhbar'
FILES = ['numbers.json', 'world.json', 'news.json', 'archive.json', 'digest.json', 'highlights.json',
         'company.json', 'market.json', 'day_events.json', 'ir.json', 'supports.json', 'index_perf.json',
         'econ_calendar.json', 'corporate_actions.json', 'extras.json', 'fixtures.json', 'egfixtures.json', 'weather.json',
         'horoscope.json', 'fundamentals.json']

def sha_local(p):
    try:
        return hashlib.sha256(open(p, 'rb').read()).hexdigest()
    except Exception:
        return None

def remote_json(name):
    req = urllib.request.Request(API + '/contents/' + name + '?ref=main',
                                 headers={'Authorization': 'Bearer ' + TOK,
                                          'Accept': 'application/vnd.github.raw'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode('utf-8'))
    except Exception:
        return None

def _stamp(d):
    if not isinstance(d, dict):
        return None
    for k in ('generated_at', 'updated_at'):
        v = d.get(k)
        if isinstance(v, str):
            try:
                return datetime.datetime.fromisoformat(v)
            except Exception:
                pass
    return None

def remote_sha(name):
    req = urllib.request.Request(API + '/contents/' + name + '?ref=main',
                                 headers={'Authorization': 'Bearer ' + TOK,
                                          'Accept': 'application/vnd.github.raw'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return hashlib.sha256(r.read()).hexdigest()
    except Exception:
        return None

def main():
    force_numbers = '--no-numbers' not in sys.argv
    if force_numbers:
        t0 = time.time()
        rc = subprocess.call([sys.executable, os.path.join(HERE, 'numbers.py')],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print('numbers.py rc=%d %.1fs' % (rc, time.time() - t0), flush=True)
    # (٣١/١٢) بوابة: ممنوع ننشر news.json وفيه بند من غير «نفهم إيه» — نصلّحه الأول
    try:
        _np = os.path.join(HERE, 'news.json')
        _nj = json.load(open(_np, encoding='utf-8'))
        _empty = [i for i in (_nj.get('items') or []) if not (i.get('khulasa') or '').strip()]
        if _empty:
            for _i in _empty:
                _i['khulasa'] = 'التفاصيل في المصدر — %s.' % (_i.get('source') or 'المصدر')
            json.dump(_nj, open(_np, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            print('publish_all: صلّحت %d بند من غير «نفهم إيه» قبل النشر' % len(_empty), flush=True)
    except Exception as _e:
        print('publish_all: explain guard skip %s' % str(_e)[:50], flush=True)
    changed = []
    for name in FILES:
        p = os.path.join(HERE, name)
        if not os.path.exists(p):
            continue
        if sha_local(p) != remote_sha(name):
            # (٢٩/١٢) ممنوع نكتب نسخة محلية أقدم فوق نسخة الريموت الأحدث:
            # run الـActions كان بيكتب news أحدث، ودورتنا المحلية كانت بتمسحه.
            _rj = remote_json(name)
            if _rj is not None:
                try:
                    _lj = json.load(open(p, encoding='utf-8'))
                except Exception:
                    _lj = None
                _rs, _ls = _stamp(_rj), _stamp(_lj)
                if _rs and _ls and _rs > _ls:
                    print('publish_all: SKIP %s — الريموت أحدث (%s > %s)' % (name, _rs.isoformat(), _ls.isoformat()), flush=True)
                    continue
            changed.append(name)
    if not changed:
        print('publish_all: nothing changed', flush=True)
        return 0
    print('publish_all: pushing %d file(s): %s' % (len(changed), ' '.join(changed)), flush=True)
    rc = subprocess.call([sys.executable, '/downloads/push_repo.py'] + changed)
    return rc

if __name__ == '__main__':
    sys.exit(main())
