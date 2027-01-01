# -*- coding: utf-8 -*-
"""مزامنة كتب/ملخصات: أي ملخص مالوش كتاب في books-<lang>.json يتضاف ككتاب،
وأي كتاب مالوش ملخص يفضل زي ما هو. الهدف: كل ملخص ظاهر في التطبيق."""
import json, os, sys, urllib.parse, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
CAIRO = datetime.timezone(datetime.timedelta(hours=2))


def load(p, default):
    try:
        return json.load(open(os.path.join(HERE, p), encoding='utf-8'))
    except Exception:
        return default


def sync(lang):
    books_p = 'books-%s.json' % lang
    sums_p = 'books-summaries-%s.json' % lang
    b = load(books_p, {})
    s = load(sums_p, {})
    S = s.get('summaries') or {}
    if not S:
        return 0, 0, 0
    books = b.get('books') or []
    have = {x.get('slug') for x in books}
    cats = set(b.get('categories') or [])
    default_cat = ('تطوير الذات' if lang == 'ar' else 'General')
    added = 0
    for slug, sm in S.items():
        if slug in have:
            continue
        title = (sm.get('title') or '').strip()
        if not title:
            continue
        cat = (sm.get('cat') or sm.get('category') or '').strip()
        if cat not in cats:
            cat = default_cat
        books.append({
            'cat': cat, 'title': title, 'author': (sm.get('author') or '').strip(),
            'why': (sm.get('oneLine') or '').strip()[:220],
            'level': sm.get('level') or ('متوسط' if lang == 'ar' else 'Medium'),
            'slug': slug,
            'url': 'https://www.goodreads.com/search?q=' +
                   urllib.parse.quote((title + ' ' + (sm.get('author') or '')).strip()),
        })
        have.add(slug)
        added += 1
    if added:
        b['books'] = books
        b['generated_at'] = datetime.datetime.now(CAIRO).isoformat()
        json.dump(b, open(os.path.join(HERE, books_p), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    orphans = [k for k in S if k not in have]
    return added, len(books), len(orphans)


if __name__ == '__main__':
    for lang in ('ar', 'en'):
        a, n, o = sync(lang)
        print('%s: كتب +%d → %d | ملخصات بلا كتاب %d' % (lang, a, n, o))
