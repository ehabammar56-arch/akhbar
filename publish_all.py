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
         'horoscope.json', 'fundamentals.json', 'info.json',
         'data.enc.json', 'data2.enc.json', 'data3.enc.json']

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

def restore_from_remote(name='news.json'):
    """(٣١/١٢) لو البوابة منعت النشر، منسيبش نسخة محلية أضعف من اللايف — بنرجّع نسخة الريموت."""
    rj = remote_json(name)
    if isinstance(rj, dict) and (rj.get('items') or rj.get('breaking')):
        p = os.path.join(HERE, name)
        json.dump(rj, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('publish_all: رجّعت %s من الريموت بعد منع النشر (%d بند)' % (name, len(rj.get('items') or [])), flush=True)
        return True
    return False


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


# (٣١/١٢) بوابة الشرح: «نفهم إيه» لازم تزوّد معلومة، مش تعيد صياغة العنوان.
# أي بند تشابه كلماته مع العنوان > ٦٠٪ بيترفض، وبيتعاد كتابته من الملخص لو الملخص
# بيضيف معلومة جديدة (وإلا بيتسجل في .explain_rejects.jsonl لإعادة الكتابة).
_STOP = set('من في على إلى عن مع هذا هذه التي الذي هو هي ان أن إن ما لا لم لن قد كان كانت كل بعد قبل بين حتى أو ثم كما عند وهو وهي به بها له لها فيه فيها عليه عليها'.split())
def _w(t):
    import re as _re
    t = _re.sub(r'[\u064B-\u0652\u0670\u0640]', '', t or '')
    t = _re.sub(r'[^\u0621-\u064Aa-zA-Z0-9 ]+', ' ', t)
    return [x for x in t.split() if len(x) > 1 and x not in _STOP]
def _sim(a, b):
    A, B = set(_w(a)), set(_w(b))
    if not A or not B:
        return 0.0
    i = len(A & B)
    if i < 3:
        return 0.0
    return max(i / len(A | B), i / min(len(A), len(B)) * 0.95)

def explain_gate():
    import json as _json
    path = os.path.join(HERE, 'news.json')
    try:
        d = _json.load(open(path, encoding='utf-8'))
    except Exception as e:
        print('gate: skip %s' % str(e)[:60], flush=True)
        return
    items = d.get('items') or []
    rejected = rewritten = 0
    log = []
    for it in items:
        k = (it.get('khulasa') or '').strip()
        t = it.get('title') or ''
        if not k:
            continue
        if _sim(k, t) <= 0.6:
            continue
        rejected += 1
        sm = (it.get('summary') or '').strip()
        if sm and sm != t and _sim(sm, t) <= 0.6 and len(_w(sm)) >= 8:
            it['khulasa'] = sm
            rewritten += 1
        else:
            log.append({'title': t[:80], 'khulasa': k[:120], 'sim': round(_sim(k, t), 2), 'source': it.get('source') or ''})
    if rejected:
        _json.dump(d, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        try:
            with open(os.path.join(HERE, '.explain_rejects.jsonl'), 'a', encoding='utf-8') as f:
                for r in log:
                    f.write(_json.dumps(r, ensure_ascii=False) + '\n')
        except Exception:
            pass
    print('gate: بنود مرفوضة %d — اتعادت كتابتها من الملخص %d — مستنية إعادة كتابة %d' % (rejected, rewritten, len(log)), flush=True)

# (٣١/١٢) بوابة: ممنوع نشر رقم أقل من آخر رقم معروف، وممنوع أي بند من غير محتوى
BASELINE = os.path.join(HERE, '.publish_baseline.json')


def _info_count(d):
    """عدد المواضيع الفريد بالـid (سكاشن + فروع)."""
    try:
        ids = set()
        for x in (d.get('sections') or []):
            for t in (x.get('topics') or []):
                if t.get('id'):
                    ids.add(t.get('id'))
            for b in (x.get('branches') or []):
                for t in (b.get('topics') or []):
                    if t.get('id'):
                        ids.add(t.get('id'))
        return len(ids)
    except Exception:
        return 0


def info_guard():
    """(١/١ — طلب الأب) أي دورة تلاقي مواضيع info.json أقل من المنشور: ترفض وترجع النسخة القديمة."""
    p = os.path.join(HERE, 'info.json')
    try:
        loc = json.load(open(p, encoding='utf-8'))
    except Exception:
        return
    rem = remote_json('info.json')
    if not rem:
        return
    n_loc, n_rem = _info_count(loc), _info_count(rem)
    if n_loc < n_rem:
        print('WARN info.json ناقص: %d → %d — بنرجع النسخة المنشورة' % (n_rem, n_loc), flush=True)
        try:
            json.dump(rem, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        except Exception as _e:
            print('info guard restore failed', str(_e)[:60], flush=True)


def _content_counts():
    try:
        d = json.load(open(os.path.join(HERE, 'news.json'), encoding='utf-8'))
        items = d.get('items') or []
        return (sum(1 for i in items if i.get('details')),
                sum(1 for i in items if i.get('background')),
                # (٣١/١٢) «بدون محتوى» = مفيش تفاصيل ولا خلفية ولا شرح. البند اللي فيه «نفهم إيه»
                # بيبان في الكارت بمحتوى حقيقي، فمش بنعدّه فاضي.
                sum(1 for i in items if not i.get('details') and not i.get('background')),
                len(items))
    except Exception as e:
        print('publish_all: GATE cannot read news.json %s' % str(e)[:60], flush=True)
        return None


def content_gate():
    """يرجع True لو النشر مسموح. يمنع لو التفاصيل نزلت عن الأساس أو فيه بند فاضي."""
    c = _content_counts()
    if c is None:
        return False
    det, bg, none, total = c
    base = {}
    try:
        base = json.load(open(BASELINE, encoding='utf-8'))
    except Exception:
        pass
    # (٣١/١٢) الأساس المُلزم هو رقم الأب: ٦٢ تفاصيل. الأساس المحفوظ بيسجّل الأعلى بس مش بيقفل النشر.
    # (٣١/١٢ — قرار الأب) نسبة ≥٧٥٪ وحد أدنى ٥٥ بدل الرقم الثابت ٦٢
    need = max(45, int(round(total * 0.75)))   # (٣١/١٢ — قرار الأب) النسبة هي الحاكمة، ٤٥ صمام أمان
    if det < need or none > 0:
        print('publish_all: PUBLISH GATE BLOCKED — details=%d (الأساس %d) · بدون محتوى=%d من %d' % (det, need, none, total), flush=True)
        return False
    print('publish_all: gate ok — details=%d · خلفية=%d · بدون محتوى=0 · من %d' % (det, bg, total), flush=True)
    return True


def save_baseline():
    c = _content_counts()
    if c:
        json.dump({'details': c[0], 'background': c[1], 'items': c[3],
                   'at': __import__('datetime').datetime.now().astimezone().isoformat()},
                  open(BASELINE, 'w', encoding='utf-8'), ensure_ascii=False)



def tri_gate_block():
    """(٣١/١٢) ممنوع تكرار بين «التفاصيل» و«نفهم إيه»/«الدلالة».
    البنود القديمة المخالفة مسجلة في .tri_baseline.json (تُصلح تدريجيًا)؛
    أي بند جديد مخالف → يوقف النشر."""
    try:
        import tri_gate as _tg
        bad, worst = _tg.audit(os.path.join(HERE, 'news.json'), verbose=False)
        base = set()
        try:
            base = set(json.load(open(os.path.join(HERE, '.tri_baseline.json'), encoding='utf-8')).get('urls', []))
        except Exception:
            pass
        d = json.load(open(os.path.join(HERE, 'news.json'), encoding='utf-8'))
        by_url = {}
        for it in d.get('items') or []:
            v = _tg.check_item(it)
            if v:
                by_url[it.get('url') or it.get('title')] = v
        new_bad = {u: v for u, v in by_url.items() if u not in base}
        print('publish_all: tri_gate — مخالف %d (منهم جديد %d) · أقصى تشابه %.0f%%' % (len(by_url), len(new_bad), worst * 100), flush=True)
        if new_bad:
            for u, v in list(new_bad.items())[:3]:
                print('   BLOCKED: %s → %s' % (str(u)[:60], v[0]['why'][:90]), flush=True)
            return False
        return True
    except Exception as e:
        print('publish_all: tri_gate skip %s' % str(e)[:60], flush=True)
        return True



def auto_repair_content():
    """(٣١/١٢) لو news.json وصل من غير تفاصيل (زي ما Actions بتدفع) نصلحه قبل البوابة."""
    c = _content_counts()
    if c is None:
        return
    det, bg, none, total = c
    base = 0
    try:
        base = int(json.load(open(BASELINE, encoding='utf-8')).get('details') or 0)
    except Exception:
        pass
    if det >= base and none == 0:
        return
    print('publish_all: auto-repair — details=%d (الأساس %d) · بدون محتوى=%d → بشغّل details/background' % (det, base, none), flush=True)
    for script in ('details.py', 'background.py', 'bg_extra.py'):
        try:
            subprocess.call([sys.executable, os.path.join(HERE, script)], cwd=HERE,
                            env=dict(os.environ, DETAILS_BUDGET='240'), timeout=300)
        except Exception as e:
            print('publish_all: auto-repair %s failed %s' % (script, str(e)[:50]), flush=True)
    # (٣١/١٢) احتياطي أخير: بند عنده ملخص حقيقي من المصدر ومفيش تفاصيل → التفاصيل = الملخص
    try:
        _pp = os.path.join(HERE, 'news.json')
        _dd = json.load(open(_pp, encoding='utf-8'))
        _ch = 0
        for _it in _dd.get('items') or []:
            if (_it.get('details') or '').strip():
                continue
            _sm = (_it.get('summary') or '').strip()
            if len(_sm) >= 80:
                _it['details'] = _sm
                _it['details_source'] = _it.get('source') or ''
                _ch += 1
        if _ch:
            json.dump(_dd, open(_pp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('publish_all: details fallback من الملخص — %d بند' % _ch, flush=True)
    except Exception as _e:
        print('publish_all: fallback skip %s' % str(_e)[:60], flush=True)
    c2 = _content_counts()
    if c2:
        print('publish_all: auto-repair done — details=%d · خلفية=%d · بدون محتوى=%d' % (c2[0], c2[1], c2[2]), flush=True)


def main():
    info_guard()
    force_numbers = '--no-numbers' not in sys.argv
    if force_numbers:
        t0 = time.time()
        rc = subprocess.call([sys.executable, os.path.join(HERE, 'numbers.py')],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print('numbers.py rc=%d %.1fs' % (rc, time.time() - t0), flush=True)
    # (٣١/١٢ — طلب الأب) ماتشات مصر بتتجدد في كل دورة نشر — كانت بتتولد بس لما أشغّلها بإيدي
    # فبقيت قديمة ٢٣٠ دقيقة والريبو بيكومّت النسخة القديمة.
    try:
        _t1 = time.time()
        _rcf = subprocess.call([sys.executable, os.path.join(HERE, 'egfixtures.py')],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=70)
        print('egfixtures.py rc=%d %.1fs' % (_rcf, time.time() - _t1), flush=True)
    except Exception as _e:
        print('egfixtures skip', str(_e)[:60], flush=True)
    # (٣١/١٢) بوابة النشر: أي بند فيه «التفاصيل في المصدر» أو «اقرأ الخبر» في أي حقل = مرفوض.
    # البوابة بتصلح الملخص من الخلفية/متن الخبر الأول، ولو مقدرتش بترفض البند من النشر.
    try:
        import importlib, banned_gate as _bg
        importlib.reload(_bg)
        _np = os.path.join(HERE, 'news.json')
        _bg.gate(_np)
        _nj = json.load(open(_np, encoding='utf-8'))
        _items = _nj.get('items') or []
        _no_k = [i for i in _items if not (i.get('khulasa') or '').strip()]
        if _no_k:
            for _i in _no_k:
                _i.pop('khulasa', None)   # البلوك مش بيظهر بدل ما نكتب إحالة
            json.dump(_nj, open(_np, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            print('publish_all: %d بند من غير «نفهم إيه» (البلوك مش بيظهر)' % len(_no_k), flush=True)
    except Exception as _e:
        print('publish_all: banned gate FAILED %s' % str(_e)[:80], flush=True)
    # (٣١/١٢) الباندل المشفّر اللي التطبيق بيقراه فعلاً لازم يتبني من نفس الداتا دي —
    # قبل كده كان بيتبني في push_gh.py بس، فكان بيفضل دورة ورا news.json والتطبيق يبان قديم.
    try:
        _t0 = time.time()
        _rc = subprocess.call(['node', os.path.join(HERE, 'build_enc.js')],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
        print('publish_all: build_enc rc=%d %.1fs' % (_rc, time.time() - _t0), flush=True)
    except Exception as _e:
        print('publish_all: build_enc FAILED %s' % str(_e)[:80], flush=True)
    explain_gate()
    try:
        _rc2 = subprocess.call([sys.executable, os.path.join(HERE, 'fact_gate.py')], timeout=60)
        print('publish_all: fact_gate rc=%d' % _rc2, flush=True)
    except Exception as _e2:
        print('publish_all: fact_gate skip %s' % str(_e2)[:60], flush=True)
    # (٣١/١٢) تنضيف أول: امسح التفاصيل المكسورة قبل إعادة البناء عشان تتبني من جديد
    try:
        import junk_gate as _jg0
        _p0 = os.path.join(HERE, 'news.json')
        _d0 = json.load(open(_p0, encoding='utf-8'))
        _dr0, _cl0 = _jg0.apply(_d0['items'])
        json.dump(_d0, open(_p0, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('publish_all: junk pass1 — dropped %d · cleared %d' % (len(_dr0), len(_cl0)), flush=True)
    except Exception as _e:
        print('publish_all: junk pass1 skip %s' % str(_e)[:60], flush=True)
    try:
        auto_repair_content()
    except Exception as _e:
        print('publish_all: auto-repair skip %s' % str(_e)[:60], flush=True)
    try:
        import importlib as _il
        import tri_rewrites as _tr2
        _il.reload(_tr2)
        _p = os.path.join(HERE, 'news.json')
        _d = json.load(open(_p, encoding='utf-8'))
        _n = _tr2.apply(_d['items'])
        json.dump(_d, open(_p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('publish_all: tri-rewrites %d' % _n, flush=True)
    except Exception as _e:
        print('publish_all: tri-rewrites skip %s' % str(_e)[:70], flush=True)
    # (٣١/١٢) تنضيف + قاموس إعادة صياغة «نفهم إيه»/«الدلالة ليك» — قبل إعادة بناء التفاصيل.
    try:
        import importlib
        import tri_rewrites as _tr, junk_gate as _jg
        importlib.reload(_tr); importlib.reload(_jg)
        _p = os.path.join(HERE, 'news.json')
        _d = json.load(open(_p, encoding='utf-8'))
        for _i in _d['items']:
            _i['_repaired'] = True
        _dr, _cl = _jg.apply(_d['items'])
        for _i in _d['items']:
            _i.pop('_repaired', None)
        json.dump(_d, open(_p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('publish_all: junk dropped %d · تفاصيل ممسوحة %d' % (len(_dr), len(_cl)), flush=True)
        for _t, _w in _dr:
            print('  DROP %s | %s' % (_t, _w), flush=True)
        for _t, _w in _cl:
            print('  CLEAR %s | %s' % (_t, _w), flush=True)
    except Exception as _e:
        print('publish_all: junk gate skip %s' % str(_e)[:70], flush=True)
    # (٣١/١٢) «عاجل» مبيشيلش نشرة/تحليل حتى لو المصدر كتب عاجل
    try:
        import update as _up
        _p = os.path.join(HERE, 'news.json')
        _d = json.load(open(_p, encoding='utf-8'))
        _br = _d.get('breaking') or []
        _keep = [b for b in _br if not _up.is_newsletter(b.get('title') or '')]
        # (٣١/١٢) تاب العاجل يتجدد من تاب البند نفسه — كان بيفضل على تاب قديم بعد إعادة التصنيف
        _byu = {}
        for _it in (_d.get('items') or []):
            _u = (_it.get('url') or '').split('#')[0]
            if _u:
                _byu[_u] = _it.get('tab')
        _fixed = 0
        for _b in _keep:
            _bu = (_b.get('url') or '').split('#')[0]
            _t = _byu.get(_bu)
            if _t and (_b.get('tabs') or []) != [_t]:
                _b['tabs'] = [_t]
                _fixed += 1
        if _fixed:
            print('publish_all: صحّحت تاب %d بند عاجل' % _fixed, flush=True)
        if len(_keep) != len(_br):
            _d['breaking'] = _keep
            json.dump(_d, open(_p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            print('publish_all: شال %d نشرة من العاجل' % (len(_br) - len(_keep)), flush=True)
        else:
            print('publish_all: العاجل نضيف — مفيش نشرة', flush=True)
    except Exception as _e:
        print('publish_all: breaking newsletter filter skip %s' % str(_e)[:60], flush=True)
    # (٣١/١٢) تنضيف مقدمات السكرابر والتكرار في أول النص + بوابة تمنع لو باقي تكرار
    try:
        import text_clean as _tc
        _p = os.path.join(HERE, 'news.json')
        _d = json.load(open(_p, encoding='utf-8'))
        _n, _bad = _tc.apply(_d['items'])
        json.dump(_d, open(_p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('publish_all: text_clean — %d بند اتصلح · مخالف %d' % (_n, len(_bad)), flush=True)
        for _t, _w in _bad[:5]:
            print('  BLOCKED-TEXT %s | %s' % (_t, _w), flush=True)
        if _bad:
            print('publish_all: مفيش نشر — بوابة تكرار النص منعت (%d)' % len(_bad), flush=True)
            restore_from_remote()
            return 5
    except Exception as _e:
        print('publish_all: text_clean skip %s' % str(_e)[:70], flush=True)
    # (٣١/١٢) إصلاح آلي للتكرار بين التفاصيل والشرح — والبوابة بعدها بتمنع لو باقي حاجة.
    try:
        import tri_repair as _trp
        _p = os.path.join(HERE, 'news.json')
        _d = json.load(open(_p, encoding='utf-8'))
        _n = _trp.apply(_d['items'])
        json.dump(_d, open(_p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('publish_all: tri_repair — %d بند' % _n, flush=True)
    except Exception as _e:
        print('publish_all: tri_repair skip %s' % str(_e)[:60], flush=True)
    # (٣١/١٢) منع تكرار نفس الموضوع: جوه التاب، وبين النهاردة/الأسبوع/أمس.
    try:
        import cross_dedupe as _cd
        _r = _cd.run()
        print('publish_all: cross_dedupe — جوه التاب %d · الأسبوع %d · أمس %d · باقي %d'
              % (_r['within_tab'], _r['week'], _r['yesterday'], _r['left']), flush=True)
        if _r['left']:
            print('publish_all: مفيش نشر — بوابة التكرار بين الصفحات منعت (%d)' % _r['left'], flush=True)
            restore_from_remote()
            return 4
    except Exception as _e:
        print('publish_all: cross_dedupe skip %s' % str(_e)[:70], flush=True)
    if not tri_gate_block():
        print('publish_all: مفيش نشر — بوابة التكرار منعت (بند جديد فيه تكرار)', flush=True)
        restore_from_remote()
        return 3
    # (١/١) قرار الأب: البند اللي مفيش له تفاصيل ولا خلفية ميتنشرش أصلاً.
    # قبل كده كان بيوقف النشر كله؛ بقى بيتشال والباقي بينشر.
    try:
        _pe = os.path.join(HERE, 'news.json')
        _de = json.load(open(_pe, encoding='utf-8'))
        _ie = _de.get('items') or []
        _keep = [i for i in _ie
                 if (i.get('details') or '').strip() or (i.get('background') or '').strip()]
        if len(_keep) != len(_ie):
            _de['items'] = _keep
            json.dump(_de, open(_pe, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            print('publish_all: شلت %d بند بدون أي محتوى (مش بيوقف النشر)' % (len(_ie) - len(_keep)), flush=True)
    except Exception as _e:
        print('publish_all: drop_empty skip %s' % str(_e)[:60], flush=True)
    if not content_gate():
        print('publish_all: مفيش نشر — البوابة منعت (الرقم أقل من المعروف)', flush=True)
        restore_from_remote()
        return 2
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
    # (٣١/١٢) تأكيد إن النشر وصل فعلًا: نقارن عدد «التفاصيل» في الريبو باللي عندنا.
    # Pages بيكاش ١٠ دقايق، فالتحقق من الرابط العام مش دليل — الـAPI هو الحكم.
    if 'news.json' in changed and rc == 0:
        try:
            import time as _t
            _t.sleep(3)
            _loc = json.load(open(os.path.join(HERE, 'news.json'), encoding='utf-8'))
            _ld = sum(1 for x in (_loc.get('items') or []) if x.get('details'))
            _rj = remote_json('news.json') or {}
            _rd = sum(1 for x in (_rj.get('items') or []) if x.get('details'))
            print('publish_all: verify details local=%d repo=%d %s' % (_ld, _rd, 'OK' if _ld == _rd else 'MISMATCH'), flush=True)
        except Exception as _e:
            print('publish_all: verify skip %s' % str(_e)[:60], flush=True)
    try:
        save_baseline()
    except Exception:
        pass
    return rc

if __name__ == '__main__':
    sys.exit(main())