# -*- coding: utf-8 -*-
"""منع تكرار نفس الموضوع في أكتر من مكان:
- جوه التاب الواحد (نفس الخبر من مصدرين).
- بين «أهم الأخبار» (news.json) و«أهم الأسبوع» (highlights.json) و«أخبار أمس» (digest.json).
الأولوية: النهاردة > الأسبوع > أمس. الأعلى أولوية بيكسب والتاني يتشال.

المطابقة بالموضوع: تطبيع + تشابه عنوان ≥٦٠٪، أو تشابه ≥٤٠٪ مع تطابق كيانتين (أسماء/أرقام/أماكن).
"""
import json, re, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
STOP = set('من في على إلى عن مع هذا هذه ذلك التي الذي كل بعد قبل بين عند خلال دون ضد منذ حتى أو و ثم لكن أن إن ما لا لم لن هو هي هم كان كانت يكون قد كما أيضا فقط غير سوى بعض أي نحو حول'.split())
NUM = re.compile(r'\d+[.,]?\d*')


def norm_words(s):
    s = re.sub(r'[\u064B-\u0652\u0670\u0640]', '', s or '')
    s = re.sub(r'[أإآ]', 'ا', s).replace('ى', 'ي').replace('ة', 'ه')
    s = re.sub(r'[^\w\s]', ' ', s)
    return [w for w in s.split() if len(w) > 2 and w not in STOP]


def sim(a, b):
    A, B = set(norm_words(a)), set(norm_words(b))
    if not A or not B:
        return 0.0
    return len(A & B) / len(A | B)


def entities(s):
    """أرقام + كلمات طويلة (أسماء/أماكن) كمفاتيح كيان."""
    out = set(NUM.findall(s or ''))
    for w in norm_words(s):
        if len(w) >= 5:
            out.add(w)
    return out


def same_story(a, b):
    ta, tb = a.get('title') or '', b.get('title') or ''
    s = sim(ta, tb)
    if s >= 0.6:
        return True, s
    ea, eb = entities(ta + ' ' + (a.get('khulasa') or '')), entities(tb + ' ' + (b.get('khulasa') or ''))
    shared = len(ea & eb)
    if s >= 0.4 and shared >= 2:
        return True, s
    return False, s


def _sort_key(it):
    # (٣١/١٢) عند التكرار نمسك النسخة اللي فيها تفاصيل حقيقية الأول، بعدين العاجل، بعدين الأحدث
    return (1 if (it.get('details') or '').strip() else 0,
            0 if it.get('google') else 1,      # (٣١/١٢) الفيد المباشر يكسب على جوجل عند نفس الخبر
            1 if it.get('breaking') else 0,
            it.get('published') or '')


def dedupe_list(items):
    """جوه نفس القايمة: يمسك الأقوى ويسيب واحد."""
    kept, dropped = [], []
    for it in sorted(items, key=_sort_key, reverse=True):
        dup = None
        for k in kept:
            ok, s = same_story(it, k)
            if ok:
                dup = (k, s)
                break
        if dup:
            dropped.append((it, dup[0], dup[1]))
        else:
            kept.append(it)
    kept.sort(key=lambda i: (i.get('published') or ''), reverse=True)
    return kept, dropped


def run(news='news.json', high='highlights.json', dig='digest.json', dry=False):
    report = {'within_tab': 0, 'week': 0, 'yesterday': 0, 'examples': [], 'left': 0}
    nj = json.load(open(os.path.join(HERE, news), encoding='utf-8'))
    news_items = nj.get('items') or []

    # 1) جوه كل تاب في أهم الأخبار
    by_tab = {}
    for it in news_items:
        by_tab.setdefault(it.get('tab') or 'world', []).append(it)
    new_items = []
    for tab, lst in by_tab.items():
        kept, dropped = dedupe_list(lst)
        report['within_tab'] += len(dropped)
        new_items.extend(kept)
    new_items.sort(key=lambda i: (i.get('published') or ''), reverse=True)
    if not dry:
        nj['items'] = new_items

    # 2) الأسبوع وأمس ضد النهاردة وضد بعض
    hp = os.path.join(HERE, high)
    dp = os.path.join(HERE, dig)
    hj = json.load(open(hp, encoding='utf-8')) if os.path.exists(hp) else None
    dj = json.load(open(dp, encoding='utf-8')) if os.path.exists(dp) else None

    def strip_against(lst, pool, counter, label):
        kept, out = [], []
        for it in lst:
            hit = None
            for p in pool:
                if (p.get('tab') or '') != (it.get('tab') or ''):
                    continue
                ok, s = same_story(it, p)
                if ok:
                    hit = (p, s)
                    break
            if hit:
                report[counter] += 1
                if len(report['examples']) < 8:
                    report['examples'].append((label, (it.get('title') or '')[:60],
                                               (hit[0].get('title') or '')[:60], round(hit[1], 2)))
            else:
                kept.append(it)
        return kept

    week_kept = []
    if hj is not None:
        week_kept = strip_against(hj.get('items') or [], new_items, 'week', 'الأسبوع ← النهاردة')
        week_kept, wd = dedupe_list(week_kept)
        report['week'] += len(wd)
    day_kept = []
    if dj is not None:
        day_kept = strip_against(dj.get('items') or [], new_items + week_kept, 'yesterday', 'أمس ← النهاردة/الأسبوع')
        day_kept, dd = dedupe_list(day_kept)
        report['yesterday'] += len(dd)

    if not dry:
        if hj is not None:
            hj['items'] = week_kept
            if isinstance(hj.get('by_tab'), dict):
                hj['by_tab'] = _reby(week_kept)
            hj['count'] = len(week_kept)
            json.dump(hj, open(hp, 'w', encoding='utf-8'), ensure_ascii=False)
        if dj is not None:
            dj['items'] = day_kept
            if isinstance(dj.get('by_tab'), dict):
                dj['by_tab'] = _reby(day_kept)
            dj['count'] = len(day_kept)
            json.dump(dj, open(dp, 'w', encoding='utf-8'), ensure_ascii=False)
        json.dump(nj, open(os.path.join(HERE, news), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    report['left'] = check(new_items, week_kept, day_kept)
    return report


def _reby(items):
    out = {}
    for it in items:
        out.setdefault(it.get('tab') or 'world', []).append(it)
    return out


def check(new_items, week, day):
    """عدد التكرارات الباقية بين التلاتة — لازم يكون صفر قبل النشر."""
    left = 0
    for a, b in ((week, new_items), (day, new_items), (day, week)):
        for x in a:
            for y in b:
                if (x.get('tab') or '') != (y.get('tab') or ''):
                    continue
                ok, _s = same_story(x, y)
                if ok:
                    left += 1
                    break
    return left


if __name__ == '__main__':
    dry = '--dry' in sys.argv
    r = run(dry=dry)
    print('cross_dedupe: جوه التاب %d · من الأسبوع %d · من أمس %d · باقي %d'
          % (r['within_tab'], r['week'], r['yesterday'], r['left']))
    for lab, a, b, s in r['examples']:
        print('  %s: %s  ⟷  %s (%.2f)' % (lab, a, b, s))
