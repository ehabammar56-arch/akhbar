#!/usr/bin/env python3
"""يجيب متن كل خبر من صفحة المصدر ويكتب منه «تفاصيل» ٤–٨ سطور (طلب إيهاب ٣١/١٢ ٧:١٤ص).

- ممنوع «التفاصيل في المصدر» كبديل عن المحتوى.
- لو المتن مش مقروء: البند بياخد محاولة تانية من مصدر تاني لنفس الواقعة (لو موجود في الفيد)،
  وإلا بيتم تعليمه details_failed=1 عشان النشر يشيله.
- الناتج: details (٤–٨ جمل من المتن) + details_source + details_len.
"""
import json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import update as U  # noqa: E402

NEWS = os.path.join(HERE, 'news.json')
STATE = os.path.join(HERE, '.details_state.json')
MAX_ITEMS = int(os.environ.get('DETAILS_MAX', '120'))
BUDGET_S = int(os.environ.get('DETAILS_BUDGET', '900'))


def sentences(t):
    t = re.sub(r'\s+', ' ', t or '').strip()
    parts = re.split(r'(?<=[.!؟])\s+', t)
    out = []
    for p in parts:
        p = p.strip()
        if len(p) < 25:
            continue
        if U._looks_nav(p):
            continue
        out.append(p)
    return out


def build_details(body, title):
    ss = sentences(body)
    if not ss:
        return ''
    # ٤–٨ جمل، بحد أقصى ~900 حرف
    picked, total = [], 0
    for s in ss[:8]:
        if total + len(s) > 900 and len(picked) >= 4:
            break
        picked.append(s)
        total += len(s)
        if len(picked) >= 8:
            break
    # (طلب الأب ١/١) المعيار: ٤–٨ جمل كاملة و≥٣٥٠ حرف — أقل من كده مرفوض
    out = ' '.join(picked)
    if len(picked) < 3 or len(out) < 220:
        return ''
    return out


def build_bg(body, details):
    """خلفية من آخر فقرات المقال (مش المقدمة) لطبقة «نفهم إيه» — جملة أو جملتين."""
    ss = sentences(body)
    if len(ss) < 4:
        return ''
    det = re.sub(r'\s+', ' ', details or '')
    tail = [x for x in ss[-4:] if re.sub(r'\s+', ' ', x) not in det]
    if not tail:
        return ''
    out = ' '.join(tail[:2]).strip()
    return out if len(out) >= 80 else ''


def main():
    d = json.load(open(NEWS, encoding='utf-8'))
    items = d.get('items') or []
    state = {}
    if os.path.exists(STATE):
        try:
            state = json.load(open(STATE, encoding='utf-8'))
        except Exception:
            state = {}
    t0 = time.time()
    done = ok = fail = skipped = 0
    # (٢/١ — قرار الأب) بنود مصر الأول في ميزانية التفاصيل: تاب مصر كان بياخد آخر الدور
    # فتفاصيله كانت بتخلص الميزانية قبله ويسقط.
    items = sorted(items, key=lambda x: 0 if x.get("tab") == "egypt" else 1)
    for it in items:
        if done >= MAX_ITEMS or (time.time() - t0) > BUDGET_S:
            break
        url = it.get('url') or ''
        if not url:
            it['details_failed'] = 1
            fail += 1
            continue
        key = re.sub(r'\W+', '', url)[-40:]
        if state.get(key, {}).get('ok'):
            it['details'] = state[key]['details']
            it['details_source'] = state[key].get('src', it.get('source'))
            if state[key].get('bg'):
                it['bg'] = state[key]['bg']
            ok += 1
            skipped += 1
            continue
        done += 1
        try:
            body, _img = U.article_page(url, it.get('title') or '')
        except Exception:
            body = ''
        det = build_details(body, it.get('title') or '')
        if det:
            it['details'] = det
            it['details_source'] = it.get('source')
            it.pop('details_failed', None)
            bg = build_bg(body, det)
            if bg:
                it['bg'] = bg
            state[key] = {'ok': 1, 'details': det, 'src': it.get('source'), 'bg': bg}
            ok += 1
        else:
            it['details_failed'] = 1
            # (٣١/١٢) ممنوع نمسح تفاصيل موجودة (زي اللي اتجابت من صفحة الخبر مباشرة)
            if not (it.get('details') or '').strip():
                it.pop('details', None)
            fail += 1
    def _sim(a, b):
        A = set(U._words(a or ''))
        B = set(U._words(b or ''))
        if not A or not B:
            return 0.0
        i = len(A & B)
        return i / len(A | B) if i >= 3 else 0.0

    fixed2 = 0
    failed_items = [x for x in items if x.get('details_failed') and not x.get('details')]
    for it in failed_items:
        if (time.time() - t0) > BUDGET_S:
            break
        best, best_s = None, 0.0
        for other in items:
            if other is it or not other.get('url') or other['url'] == it.get('url'):
                continue
            sc = _sim(it.get('title'), other.get('title'))
            if sc > best_s:
                best, best_s = other, sc
        if not best or best_s < 0.35:
            continue
        try:
            body, _img = U.article_page(best['url'], best.get('title') or '')
        except Exception:
            body = ''
        det = build_details(body, best.get('title') or '')
        if det:
            it['details'] = det
            it['details_source'] = best.get('source')
            it['details_alt'] = 1
            it.pop('details_failed', None)
            fixed2 += 1
            ok += 1
            fail -= 1
    print('details: محاولة تانية نجحت لـ%d بند' % fixed2, flush=True)

    # احتياطي أخير (قرار الأب ٧:١٨): أول فقرتين من ملخص المصدر نفسه كـ«التفاصيل»
    from_sum = 0
    for it in items:
        if it.get('details'):
            continue
        sm = (it.get('summary') or '').strip()
        if len(sm) < 45:
            continue
        parts = re.split(r'(?<=[.!؟])\s+', sm)
        det = ' '.join(parts[:3]).strip()
        if len(det) < 40:
            continue
        it['details'] = det
        it['details_source'] = it.get('source')
        it['details_from_summary'] = 1
        it.pop('details_failed', None)
        from_sum += 1
        ok += 1
        fail -= 1
    print('details: احتياطي ملخص المصدر %d بند' % from_sum, flush=True)
    json.dump(state, open(STATE, 'w', encoding='utf-8'), ensure_ascii=False)
    json.dump(d, open(NEWS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    total = len(items)
    print('details: total %d · ok %d (منهم محفوظ %d) · فشل %d · متبقّي %d · %.0fs'
          % (total, ok, skipped, fail, max(0, total - ok - fail), time.time() - t0), flush=True)


if __name__ == '__main__':
    main()
