# -*- coding: utf-8 -*-
"""تعويض مواعيد الإشعارات: لو موعد عدّى ومفيش سطر في .daily_log.jsonl، يبعته فورًا — مرة واحدة بس.
بيتنادى من الدورة الدورية كل ١٥ دقيقة."""
import json, os, sys, datetime, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, '.daily_log.jsonl')
SLOTS = [('08:00', '--morning'), ('12:30', '--noon'), ('17:00', '--afternoon'), ('21:00', '--evening')]
MAX_LATE_MIN = 240          # لو فات أكتر من ٤ ساعات، منبعتش (إشعار قديم مش مفيد)

def logged_today(slot):
    try:
        for line in open(LOG, encoding='utf-8'):
            r = json.loads(line)
            at = r.get('at', '')
            if at[:10] == datetime.date.today().isoformat() and at[11:16] >= slot and r.get('slot') == slot:
                return True
    except Exception:
        pass
    return False

def main():
    dry = '--dry' in sys.argv
    now = datetime.datetime.now().astimezone()
    # (٣١/١٢ — طلب الأب) ساعات هدوء: ممنوع أي push من ٢٣:٠٠ لـ٠٧:٠٠ — أي موعد فات
    # بيتأجل لأول موعد بعد ٧ص بدل ما يتبعت بالليل.
    try:
        import notify_policy as _NP
        if _NP.quiet_hours(now) and not dry:
            print('daily_catchup: ساعات هدوء (٢٣:٠٠–٠٧:٠٠) — مفيش إرسال')
            return
    except Exception:
        pass
    out = []
    for slot, mode in SLOTS:
        hh, mm = map(int, slot.split(':'))
        due = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        late = (now - due).total_seconds() / 60
        if late < 5 or late > MAX_LATE_MIN:
            continue
        if logged_today(slot):
            continue
        out.append((slot, mode, round(late)))
        if not dry:
            rc = subprocess.call([sys.executable, os.path.join(HERE, 'daily_push.py'), mode],
                                 cwd=HERE, timeout=90)
            rec = {'at': now.isoformat(), 'slot': slot, 'mode': mode, 'catchup': True, 'rc': rc}
            open(LOG, 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n')
    print('daily_catchup: %s' % (out or 'nothing due'))

if __name__ == '__main__':
    main()
