#!/usr/bin/env python3
"""دالة عدّ الكلمات الموحّدة — نفس اللي البادج بيحسب بيها: نص الملخص بس.

oneLine + intro + why + (heading + text + body + points) لكل قسم + paras.
من غير keyIdeas ولا quotes (دي مش متن الملخص، وهي اللي كانت بتضخّم الرقم).
"""

def sum_words(sm):
    if not sm:
        return 0
    parts = []

    def add(x):
        if isinstance(x, str):
            parts.append(x)

    add(sm.get('oneLine')); add(sm.get('intro')); add(sm.get('why'))
    for s in (sm.get('sections') or []):
        if not isinstance(s, dict):
            continue
        add(s.get('heading')); add(s.get('text')); add(s.get('body'))
        for p in (s.get('points') or []):
            add(p)
    for p in (sm.get('paras') or []):
        add(p)
    t = ' '.join(x for x in parts if x)
    return len([w for w in t.replace('\n', ' ').split(' ') if w])
