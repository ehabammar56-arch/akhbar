# -*- coding: utf-8 -*-
"""فحص عشوائي لعشرة كروت من إصدار: الشرح والدلالة متصلين بعنوانهم بكيان."""
import json, random, sys, importlib.util, os

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('upd', os.path.join(HERE, 'update.py'))
upd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(upd)

path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'news.json')
n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
d = json.load(open(path, encoding='utf-8'))
items = d.get('items') or []
df = upd.title_df(items)
tmpl = {"خبر مصري؛ المتابعة هنا لمتابعة أثره على الأسعار والخدمات في مصر.",
        "خبر خارجي؛ تأثيره بيوصل لمصر عبر الأسعار والطاقة والاستيراد.",
        "خبر أسواق؛ الأسعار في التاب بتتحدث لوحدها مع كل قراءة.",
        "خبر بورصة مصرية؛ الأرقام في كروت المؤشرات فوق محدثة.",
        "خبر بورصة عالمية؛ بيأثر على شهية المخاطرة والأسواق الناشئة.",
        "خبر رياضي؛ مالوش أثر اقتصادي.",
        "خبر طقس؛ بيفرق في التنقل والزراعة والكهرباء.",
        "معلومة عامة؛ مصدرها مكتوب جنبها.",
        "دليل قراءة؛ مالوش أثر اقتصادي."}
random.seed()
pick = random.sample(items, min(n, len(items)))
fail = 0
for i in pick:
    kh = (i.get('khulasa') or '').strip()
    dl = (i.get('dalala') or '').strip()
    kh_ok = bool(kh) and (kh.startswith('التفاصيل') or upd._tied_to_title(kh, i.get('title')))
    boiler = bool(kh) and not kh.startswith('التفاصيل') and upd._is_boilerplate(kh, i)
    dup = bool(kh) and not kh.startswith('التفاصيل') and not (upd._words(kh) - upd._words(i.get('title')))
    if boiler or dup:
        kh_ok = False
    if dl in tmpl or dl.endswith('تاب أرقام.'):
        dl_kind = 'قالب/أرقام'
        dl_ok = True
    else:
        dl_kind = 'حقيقية'
        dl_ok = upd._dalala_tied(dl, i, df)
    bad = not (kh_ok and dl_ok)
    why = []
    if boiler:
        why.append('بلربويت')
    if dup:
        why.append('عنوان مكرر')
    if not dl_ok:
        why.append('دلالة غير متصلة')
    fail += 1 if bad else 0
    print('%s | %s | %s%s' % ('FAIL' if bad else 'OK  ', i.get('tab'), (i.get('title') or '')[:55],
                              ('  ← ' + ' · '.join(why)) if why else ''))
    print('     نفهم إيه: %s' % kh[:100])
    print('     الدلالة [%s]: %s' % (dl_kind, dl[:100]))
print('---\nفشل %d من %d' % (fail, len(pick)))
sys.exit(1 if fail else 0)
