# -*- coding: utf-8 -*-
"""ماتشات الأندية المصرية: النهاردة (كل البطولات) + الجولة الجاية من الدوري المصري.
المصدر: بطولات (btolat.com) — التوقيت بتوقيت القاهرة زي ما المصدر بينشره.
"""
import json, os, re, sys, datetime
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15'
TODAY_URL = 'https://www.btolat.com/match-score'
LEAGUE_URL = 'https://www.btolat.com/league/fixtures/1193/premier-league'

EG_CLUBS = ['الأهلي', 'الزمالك', 'بيراميدز', 'المصري', 'سموحة', 'الاتحاد السكندري', 'إنبي', 'الشرقية إنبي',
            'بتروجيت', 'منتخب السويس', 'الجونة', 'غزل المحلة', 'المقاولون العرب', 'البنك الاهلي', 'البنك الأهلي',
            'سيراميكا', 'مودرن سبورت', 'وادي دجلة', 'أبو قير', 'بترول أسيوط', 'القناة', 'طلائع الجيش', 'زد',
            'الإسماعيلي', 'فاركو', 'المصري البورسعيدي']
MONTHS = {'يناير': 1, 'فبراير': 2, 'مارس': 3, 'أبريل': 4, 'ابريل': 4, 'مايو': 5, 'يونيو': 6,
          'يوليو': 7, 'أغسطس': 8, 'اغسطس': 8, 'سبتمبر': 9, 'أكتوبر': 10, 'اكتوبر': 10,
          'نوفمبر': 11, 'ديسمبر': 12}
DATE_RE = re.compile(r'(\d{1,2})\s+(\S+)\s+(\d{4})')
WEEK_RE = re.compile(r'الاسبوع\s+(\d+)')
TIME_RE = re.compile(r'^(\d{1,2}):(\d{2})\s*([مص])$')
SKIP = {'اخبار', 'فيديو', 'ترتيب', 'مباريات', 'نبّهني بالأهداف', 'لم تبدأ'}


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'ar,en'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode('utf-8', 'ignore')


def lines_of(html):
    t = re.sub(r'<script[\s\S]*?</script>', '', html)
    t = re.sub(r'<style[\s\S]*?</style>', '', t)
    t = re.sub(r'<[^>]+>', '\n', t)
    return [x.strip() for x in t.split('\n') if x.strip()]


def to24(h, m, ap):
    h = int(h) % 12
    if ap == 'م':
        h += 12
    return '%02d:%02d' % (h, int(m))


# (٣١/١٢ — طلب الأب) نفس الماتش كان بيظهر مرتين: «دوقرة × الرمثا» و«Doqarah × الرمثا».
# بنوحّد الأسماء (ماب يدوي للأندية الأجنبية المتكررة) وبنشيل التشكيل قبل المقارنة.
ALIAS = {
    'Doqarah': 'دوقرة', 'Dokara': 'دوقرة', 'Daqahlya': 'الدقهلية',
    'Al-Ramtha': 'الرمثا', 'Ramtha': 'الرمثا', 'Al Ramtha': 'الرمثا',
    'Al-Faisaly': 'الفيصلي', 'Al-Jazeera': 'الجزيرة', 'Al-Wehdat': 'الوحدات',
    'Al-Hussein': 'الحسين', 'Shabab Al-Ordon': 'شباب الأردن', "Ma'an": 'معان',
    'Al-Ahli': 'الأهلي', 'Zamalek': 'الزمالك', 'Pyramids': 'بيراميدز',
    'Ismaily': 'الإسماعيلي', 'Smouha': 'سموحة', 'Masry': 'المصري',
}


# (١/١ — طلب الأب) المصدر بيسمّي فريق بتروجيت «منتخب السويس بتروجيت» (اسمين ملزوقين).
# الدليل من نفس المصدر: رابط الفريق /team/8947/petrojet — يعني الفريق بتروجيت.
TEAM_FIX = {'منتخب السويس بتروجيت': 'بتروجيت'}


def fix_team(n):
    n = (n or '').strip()
    return TEAM_FIX.get(n, n)


def norm_team(n):
    n = fix_team((n or '').strip())
    n = ALIAS.get(n, n)
    n = re.sub(r'[إأآٱ]', 'ا', n).replace('ة', 'ه').replace('ى', 'ي')
    n = re.sub(r'\s+', ' ', n)
    return n


FOREIGN_Q = ('السعودي', 'الإماراتي', 'القطري', 'الكويتي', 'البحريني', 'العماني', 'الأردني',
             'العراقي', 'المغربي', 'التونسي', 'الجزائري', 'الليبي', 'السوري', 'اللبناني', 'السوداني')


def eg_club(name):
    # (١/١ — طلب إيهاب) «الأهلي السعودي» مش الأهلي المصري: أي فريق عليه صفة بلد تاني ميتحسبش مصري
    n = name or ''
    if any(q in n for q in FOREIGN_Q):
        return ''
    for c in EG_CLUBS:
        if c in n:
            return c
    return ''


CARD_RE = re.compile(r"<li id='m_\d+' class=\"item ([^\"]+)\" title=\"مباراة (.+?) و (.+?) فى (.+?)\">(.*?)</li>", re.S)
STATE_AR = {'Playing': 'جارية', 'Finished': 'انتهت', 'NotStarted': 'لم تبدأ'}


def parse_cards(html):
    """(٣١/١٢ — طلب الأب) الحالة والنتيجة من كارت الماتش نفسه:
    class="item Playing|Finished|NotStarted" + team1Score/team2Score."""
    out = []
    for m in CARD_RE.finditer(html or ''):
        cls, home, away, league, blk = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5)
        state = 'لم تبدأ'
        for k, v in STATE_AR.items():
            if k in cls:
                state = v
        s1 = re.search(r'class="team1Score">\s*(\d+)', blk)
        s2 = re.search(r'class="team2Score">\s*(\d+)', blk)
        score = ''
        if s1 and s2 and state != 'لم تبدأ':
            score = '%s - %s' % (s1.group(1), s2.group(1))
        # الوقت من الكارت نفسه (05:10 م) والحالة من status-badge
        tb = re.search(r'class="match-time">\s*([^<]*)<', blk)
        tt = (tb.group(1) or '').strip() if tb else ''
        time24 = ''
        tm2 = re.match(r'(\d{1,2}):(\d{2})\s*([مص])', tt)
        if tm2:
            try:
                time24 = to24(tm2.group(1), tm2.group(2), tm2.group(3))
            except Exception:
                time24 = ''
        sb = re.search(r'class="status-badge">\s*([^<]*)<', blk)
        st_text = (sb.group(1) or '').strip() if sb else ''
        if state == 'لم تبدأ' and st_text and st_text not in ('لم تبدأ',):
            state = st_text
        out.append({'home': fix_team(home), 'away': fix_team(away), 'league': league.strip(),
                    'state': state, 'score': score, 'time': time24})
    return out


def overlay_states(matches, cards):
    idx = {(norm_team(c['home']), norm_team(c['away'])): c for c in cards}
    n = 0
    for m in matches:
        c = idx.get((norm_team(m.get('home')), norm_team(m.get('away'))))
        if not c:
            continue
        m['state'] = c['state']
        if c.get('score'):
            m['score'] = c['score']
        n += 1
    return n


def parse_today(html):
    ls = lines_of(html)
    comp, out = '', []
    for i, ln in enumerate(ls):
        tm = TIME_RE.match(ln)
        if tm and i >= 2 and i + 1 < len(ls):
            home, state, away = ls[i - 2], ls[i - 1], ls[i + 1]
            if home in SKIP or away in SKIP or DATE_RE.search(away) or len(home) > 40 or len(away) > 40:
                continue
            if state not in ('لم تبدأ',) and not re.match(r'^\d+\s*[-–]\s*\d+$', state):
                continue
            out.append({'home': home, 'away': away, 'time': to24(tm.group(1), tm.group(2), tm.group(3)),
                        'state': state, 'league': comp, 'eg': bool(eg_club(home) or eg_club(away))})
            continue
        if ln in ('اخبار', 'فيديو', 'ترتيب', 'مباريات'):
            # السطر اللي قبلهم هو اسم البطولة
            if i >= 1 and ls[i - 1] not in SKIP and len(ls[i - 1]) < 40:
                comp = ls[i - 1]
            continue
    # شيل التكرار
    seen, clean = set(), []
    for m in out:
        k = (m['home'], m['away'])
        if k in seen:
            continue
        seen.add(k)
        clean.append(m)
    return clean


def parse_round(html):
    ls = lines_of(html)
    week, cur, out = '', None, []
    i = 0
    while i < len(ls):
        ln = ls[i]
        w = WEEK_RE.search(ln)
        if w:
            week = 'الجولة ' + w.group(1)
            i += 1
            continue
        d = DATE_RE.search(ln)
        if d and len(ln) < 40:
            mon = MONTHS.get(d.group(2))
            if mon:
                cur = '%04d-%02d-%02d' % (int(d.group(3)), mon, int(d.group(1)))
            i += 1
            continue
        tm = TIME_RE.match(ln)
        if cur and tm and i >= 2:
            home, away = ls[i - 2], ls[i + 1] if i + 1 < len(ls) else ''
            if home and away and not DATE_RE.search(away) and len(home) < 40 and len(away) < 40:
                out.append({'date': cur, 'time': to24(tm.group(1), tm.group(2), tm.group(3)),
                            'home': home, 'away': away, 'state': ls[i - 1],
                            'league': 'الدوري المصري', 'round': week, 'eg': True})
            i += 2
            continue
        i += 1
    seen, clean = set(), []
    for m in out:
        k = (m['home'], m['away'], m['date'])
        if k in seen:
            continue
        seen.add(k)
        clean.append(m)
    return clean


def enrich(matches):
    """الملعب والجولة من صفحة تفاصيل الماتش على نفس المصدر (لو متاحين)."""
    if not matches:
        return matches
    try:
        idx = get(TODAY_URL)
        ids = re.findall(r'/matches/details/(\d+)', idx)
    except Exception:
        return matches
    for m in matches:
        for mid in ids[:40]:
            try:
                h = get('https://www.btolat.com/matches/details/' + mid)
            except Exception:
                continue
            ti = (re.search(r'<title>(.*?)</title>', h) or ['', ''])[1]
            aw = m['away'].split()[0] if m['away'] else ''
            if m['home'] in ti and (m['away'] in ti or (len(aw) > 3 and aw in ti)):
                st = re.findall(r'(?:استاد|ملعب)\s*[^<"]{2,40}', h)
                rd = re.findall(r'(?:الجولة|المجموعة)\s*[^<"]{0,18}', h)
                if st:
                    m['stadium'] = st[0].strip()
                if rd:
                    m['round'] = rd[0].strip()
                break
    return matches


def main():
    # (١/١) التاريخ من توقيت القاهرة لحظة البناء — مش من ساعة السيرفر ولا من الكاش
    try:
        from zoneinfo import ZoneInfo as _ZI
        today = datetime.datetime.now(_ZI("Africa/Cairo")).date()
    except Exception:
        today = datetime.date.today()
    doc = {'generated_at': datetime.datetime.now().astimezone().replace(microsecond=0).isoformat(),
           'source': 'btolat.com', 'league': 'الدوري المصري', 'today': [], 'matches': []}
    try:
        _html = get(TODAY_URL)
        _cards0 = parse_cards(_html)
        if _cards0:
            # (٣١/١٢ — طلب الأب) الكروت فيها الحالة والنتيجة والوقت — بنبني منها مباشرة
            allm = [{'home': c['home'], 'away': c['away'], 'league': c['league'],
                     'state': c['state'], 'score': c.get('score') or '', 'time': c.get('time') or '',
                     'date': today.isoformat(),
                     'eg': bool(eg_club(c['home']) or eg_club(c['away']))} for c in _cards0]
        else:
            allm = parse_today(_html)
        # (٣١/١٢) الحالة والنتيجة من كروت الماتشات — كانت الحالة ثابتة «لم تبدأ» للكل
        _cards = parse_cards(_html)
        _n = overlay_states(allm, _cards)
        print('egfixtures states: %d/%d ماتش اتقرأ منهم الحالة · %s' % (
            _n, len(allm), ' · '.join('%s %s %s' % (c['home'], c['state'], c.get('score') or '') for c in _cards[:5])),
            file=sys.stderr)
        # أي ماتش عدّى وقته المعلن ١٥ دقيقة ولسه «لم تبدأ» = عيب لازم يبان
        _now = datetime.datetime.now()
        for m in allm:
            try:
                _t = datetime.datetime.strptime(m.get('time') or '', '%H:%M').replace(
                    year=_now.year, month=_now.month, day=_now.day)
                if (_now - _t).total_seconds() > 15 * 60 and m.get('state') == 'لم تبدأ':
                    print('WARN match_state: %s × %s بدأت %s ومافيش حالة' % (m.get('home'), m.get('away'), m.get('time')),
                          file=sys.stderr)
            except Exception:
                pass
        # (٣١/١٢) كاش أوقات: المصدر بيخفي وقت الماتش وهو جاري — بنحفظه أول ما يظهر
        _tp = os.path.join(HERE, '.eg_times.json')
        try:
            _times = json.load(open(_tp, encoding='utf-8'))
        except Exception:
            _times = {}
        for _m in allm:
            _k = norm_team(_m.get('home')) + '|' + norm_team(_m.get('away'))
            if (_m.get('time') or '').strip():
                _times[_k] = _m['time']
            elif _times.get(_k):
                _m['time'] = _times[_k]
        try:
            json.dump(_times, open(_tp, 'w', encoding='utf-8'), ensure_ascii=False)
        except Exception:
            pass
        doc['all'] = allm
        doc['today'] = enrich([dict(m) for m in allm if m.get('eg')])
        doc['date'] = today.isoformat()
    except Exception as e:
        print('egfixtures today fail', e, file=sys.stderr)
    try:
        rnd = parse_round(get(LEAGUE_URL))
        fut = [m for m in rnd if m['date'] >= today.isoformat()]
        fut.sort(key=lambda m: (m['date'], m['time']))
        doc['matches'] = fut
    except Exception as e:
        print('egfixtures round fail', e, file=sys.stderr)
    # merge with an earlier scrape of the same day: started matches drop off the source page
    prev_path = os.path.join(HERE, 'egfixtures.json')
    try:
        prev = json.load(open(prev_path, encoding='utf-8'))
    except Exception:
        prev = None
    _RANK = {'لم تبدأ': 0, 'جارية': 1, 'انتهت': 2}
    _live_keys = {(norm_team(m.get('home')), norm_team(m.get('away'))) for m in (doc.get('all') or [])}
    if prev and prev.get('date') == doc.get('date'):
        for key in ('today', 'all'):
            seen = {(norm_team(m.get('home')), norm_team(m.get('away'))) for m in (doc.get(key) or [])}
            merged = list(doc.get(key) or [])
            _byk = {(norm_team(x.get('home')), norm_team(x.get('away'))): x for x in merged}
            for m in (prev.get(key) or []):
                # (١/١ — طلب إيهاب) ماتش مش مصري ميتنقلش من النسخة القديمة لـ«today»
                if key == 'today' and not (eg_club(m.get('home')) or eg_club(m.get('away'))):
                    continue
                k = (norm_team(m.get('home')), norm_team(m.get('away')))
                if k not in seen:
                    seen.add(k)
                    merged.append(m)
                else:
                    # (٣١/١٢) الماتش الجاري المصدر مش بيبعت وقته — بنكمّل وقت النسخة السابقة
                    cur = _byk.get(k)
                    if cur is not None and not (cur.get('time') or '').strip() and (m.get('time') or '').strip():
                        cur['time'] = m['time']
                    # (٣١/١٢ — طلب الأب) الحالة مبتنزلش لورا: انتهت > جارية > لم تبدأ
                    if cur is not None and _RANK.get(m.get('state') or '', 0) > _RANK.get(cur.get('state') or '', 0):
                        cur['state'] = m['state']
                        if not (cur.get('score') or '').strip() and (m.get('score') or '').strip():
                            cur['score'] = m['score']
            doc[key] = merged
    for key in ('today', 'all', 'matches'):
        _out, _seen = [], set()
        for m in (doc.get(key) or []):
            k = (norm_team(m.get('home')), norm_team(m.get('away')))
            if k in _seen:
                continue
            _seen.add(k)
            _out.append(m)
        if key in doc:
            doc[key] = _out
    # (٢/١ — طلب الأب) «today» ما يتكتبش بإيد ولا يورث من النسخة القديمة: بيتحسب من «all»
    # في كل دورة. وقرار إيهاب (٢١/١٢): الكارت يعرض ماتشات النهاردة كلها — كل بطولة —
    # والأندية المصرية الأول، فبنحط today = كل ماتشات النهاردة و today_eg = المصري بس.
    _today_all = [dict(m) for m in (doc.get('all') or [])]
    _today_eg = enrich([dict(m) for m in _today_all if m.get('eg')])
    _rank = {'لم تبدأ': 0, 'جارية': 1, 'انتهت': 2}
    _today_all.sort(key=lambda m: (0 if m.get('eg') else 1,
                                   1 if (m.get('state') or '') == 'انتهت' else 0,
                                   m.get('time') or ''))
    doc['today'] = _today_all
    doc['today_eg'] = _today_eg
    # (٣١/١٢ — طلب الأب) المصدر بيمسح الماتش لما يخلص: اللي عندنا في الكاش بيتقفل «انتهت»
    # بالنتيجة اللي اتسجلت، ومبينزلش لـ«لم تبدأ» أبدًا. اللي المصدر لسه بيبعته — كلامه هو الحاكم.
    _now2 = datetime.datetime.now()
    _nowiso = _now2.isoformat(timespec='seconds')
    _stp = os.path.join(HERE, '.eg_states.json')
    try:
        _st = json.load(open(_stp, encoding='utf-8'))
    except Exception:
        _st = {}
    for _m in (doc.get('all') or []) + (doc.get('today') or []):
        _k = norm_team(_m.get('home')) + '|' + norm_team(_m.get('away'))
        _s = _m.get('state') or 'لم تبدأ'
        _rec = _st.get(_k) or {}
        if _rec.get('state') != _s:
            _rec = {'state': _s, 'at': _nowiso}
            _st[_k] = _rec
        if _s == 'انتهت':
            continue
        _live = (norm_team(_m.get('home')), norm_team(_m.get('away'))) in _live_keys
        _mins = None
        try:
            _t = datetime.datetime.strptime((_m.get('time') or ''), '%H:%M')
            _d = _m.get('date') or _now2.date().isoformat()
            _dt = datetime.datetime.strptime(_d, '%Y-%m-%d').replace(
                hour=_t.hour, minute=_t.minute)
            _mins = (_now2 - _dt).total_seconds() / 60.0
        except Exception:
            _mins = None
        # (٣١/١٢ — طلب الأب) أي ماتش عدّى انطلاقه ١٣٠ دقيقة ولسه «جارية» = انتهى،
        # حتى لو المصدر لسه بيقول Playing (المصدر بيسيب الكارت جاري بالغلط).
        _stuck = (_s == 'جارية' and _mins is not None and _mins > 130)
        if not _stuck and not _live:
            _stuck = (_mins is not None and _mins > 150)
        if not _stuck and not _live and _s == 'جارية':
            try:
                _stuck = (_now2 - datetime.datetime.fromisoformat(_rec['at'])).total_seconds() > 150 * 60
            except Exception:
                _stuck = False
        if _stuck:
            _m['state'] = 'انتهت'
            _st[_k] = {'state': 'انتهت', 'at': _nowiso}
            print('match closed: %s × %s (كانت %s · %s)' % (
                _m.get('home'), _m.get('away'), _s, _m.get('score') or 'بدون نتيجة'), file=sys.stderr)
    try:
        json.dump(_st, open(_stp, 'w', encoding='utf-8'), ensure_ascii=False)
    except Exception:
        pass
    # (١/١ — طلب الأب) ممنوع الشريط يعرض ماتشات يوم فات بتاريخه
    _d0 = doc.get('date') or ''
    for _k in ('today', 'all'):
        _before = len(doc.get(_k) or [])
        doc[_k] = [m for m in (doc.get(_k) or [])
                   if not (m.get('date') and _d0 and m.get('date') < _d0)]
        if _before != len(doc[_k]):
            print('egfixtures: شلت %d ماتش من يوم فات من %s' % (_before - len(doc[_k]), _k), file=sys.stderr)
    doc['matches'] = [m for m in (doc.get('matches') or []) if (m.get('date') or '') >= _d0]
    json.dump(doc, open(prev_path, 'w', encoding='utf-8'), ensure_ascii=False)
    t = doc['today']
    print('egfixtures all', len(doc.get('all') or []), 'leagues', len({m['league'] for m in (doc.get('all') or [])}), '| today', len(t), '(eg', len(doc.get('today_eg') or []), ') |', ' · '.join('%s %s × %s (%s)' % (m['time'], m['home'], m['away'], m.get('stadium') or m['league']) for m in t[:4]),
          '|| next', len(doc['matches']), 'round', doc['matches'][0]['round'] if doc['matches'] else '-')
    return 0


if __name__ == '__main__':
    sys.exit(main())
