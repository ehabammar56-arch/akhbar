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


def norm_team(n):
    n = (n or '').strip()
    n = ALIAS.get(n, n)
    n = re.sub(r'[إأآٱ]', 'ا', n).replace('ة', 'ه').replace('ى', 'ي')
    n = re.sub(r'\s+', ' ', n)
    return n


def eg_club(name):
    for c in EG_CLUBS:
        if c in (name or ''):
            return c
    return ''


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
    today = datetime.date.today()
    doc = {'generated_at': datetime.datetime.now().astimezone().replace(microsecond=0).isoformat(),
           'source': 'btolat.com', 'league': 'الدوري المصري', 'today': [], 'matches': []}
    try:
        allm = parse_today(get(TODAY_URL))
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
    if prev and prev.get('date') == doc.get('date'):
        for key in ('today', 'all'):
            seen = {(norm_team(m.get('home')), norm_team(m.get('away')), m.get('time')) for m in (doc.get(key) or [])}
            merged = list(doc.get(key) or [])
            for m in (prev.get(key) or []):
                k = (norm_team(m.get('home')), norm_team(m.get('away')), m.get('time'))
                if k not in seen:
                    seen.add(k)
                    merged.append(m)
            doc[key] = merged
    for key in ('today', 'all', 'matches'):
        _out, _seen = [], set()
        for m in (doc.get(key) or []):
            k = (norm_team(m.get('home')), norm_team(m.get('away')), m.get('time') or m.get('date'))
            if k in _seen:
                continue
            _seen.add(k)
            _out.append(m)
        if key in doc:
            doc[key] = _out
    json.dump(doc, open(prev_path, 'w', encoding='utf-8'), ensure_ascii=False)
    t = doc['today']
    print('egfixtures all', len(doc.get('all') or []), 'leagues', len({m['league'] for m in (doc.get('all') or [])}), '| eg today', len(t), '|', ' · '.join('%s %s × %s (%s)' % (m['time'], m['home'], m['away'], m.get('stadium') or m['league']) for m in t[:4]),
          '|| next', len(doc['matches']), 'round', doc['matches'][0]['round'] if doc['matches'] else '-')
    return 0


if __name__ == '__main__':
    sys.exit(main())
