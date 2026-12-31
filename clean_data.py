#!/usr/bin/env python3
"""تنظيف بيانات نبض: يفك الـentities، يشيل الوسوم، يمنع النص الإنجليزي وأي رسالة تقنية، ويوحّد أسماء المصادر."""
import json, re, html, os, sys

FRAG_FIXED = 0
SOURCE_MAP = {
    "www.alghad.tv": "قناة الغد", "alghad.tv": "قناة الغد",
    "Euronews": "يورونيوز", "Reuters": "رويترز", "Goal.com": "جول",
    "Daily Forex": "ديلي فوركس", "Copts United": "أقباط يونايتد",
    "www.theconnectmoney.com": "ذا كونكت موني", "theconnectmoney.com": "ذا كونكت موني",
    "TradingView": "ترايدنج فيو",
}

TAG = re.compile(r"<[^>]{1,60}>")
ENT = re.compile(r"&(#\d+|#x[0-9a-f]+|[a-z]+);", re.I)
WS = re.compile(r"[\s\u200b\u200e\u200f\ufeff]+")
BAD = re.compile(
    r"(made us think that you are a bot|solve this CAPTCHA|captcha|cloudflare|access denied|"
    r"attention required|enable javascript|permission to access|404 not found|403 forbidden|"
    r"please (?:try|enable|check)|request blocked|just a moment)",
    re.I)
BAD_FIELDS = re.compile(r"^\s*(undefined|null|n/?a|nan|—|-)?\s*$", re.I)
JUNK = re.compile(
    r"(\bcopy (?:the )?link\b|\bgetty images\b|\bphoto\s*:\s*[A-Za-z]+|\bimage\s*:\s*[A-Za-z]+|"
    r"video ad feedback|\bread more\b|\badvertisement\b|\bsubscribe\b|\bsign in\b|\blog ?in\b|\bshare\b|"
    r"شارك الخبر|أضف تعليق|اقرأ أيضا|اقرأ أيضاً|تابعنا على|إعلان|نسخة للطباعة)", re.I)


# (٣١/١٢) جملة مقطوعة من أولها: بتبدأ برقم أو قوس قافل. بند «جاوة» طلع «6.1 درجات …
# USGS).» كخلاصة، فالكارت والإشعار كانوا بيبدأوا في نص الكلام. بنعيد بناءها من الملخص.
_MID = re.compile(r'^[\)\]\»"\.,،؛]')
_DIGIT_FRAG = re.compile(r'^\d+(?:[.,]\d+)?\s*(?:في|من|على|درجات|كم|كيلو|متر|%|بالمية|شخص|قتيل|مصاب|عام|سنة|جنيه|دولار)')

def _balanced(t):
    t = re.sub(r'\s+', ' ', t or '').strip()
    for op, cl in (('(', ')'), ('[', ']'), ('«', '»')):
        if t.count(cl) > t.count(op):
            for _ in range(t.count(cl) - t.count(op)):
                i = t.find(cl)
                if i < 0:
                    break
                t = (t[:i] + t[i + 1:]).strip()
        elif t.count(op) > t.count(cl):
            t = t + cl * (t.count(op) - t.count(cl))
    return t

def _is_frag(t):
    t = (t or '').strip()
    return bool(_MID.match(t) or _DIGIT_FRAG.match(t))

FALLBACK_PREFIX = "التفاصيل في المصدر"

def ensure_explain(it):
    """(٣١/١٢) كل كارت لازم يبقى فيه سطر «نفهم إيه»: لو الخلاصة فاضية نكتب الاحتياطي المتفق عليه."""
    if (it.get('khulasa') or '').strip():
        return 0
    it['khulasa'] = '%s — %s.' % (FALLBACK_PREFIX, it.get('source') or 'المصدر')
    return 1

def fix_fragment(it):
    kh = it.get('khulasa') or ''
    if kh and not _is_frag(kh):
        it['khulasa'] = _balanced(kh)
        return 0
    sm = (it.get('summary') or '').strip()
    first = ''
    if sm and not _is_frag(sm):
        first = re.split(r'(?<=[.!؟])\s+', re.sub(r'\s+', ' ', sm))[0]
    if len(first) >= 25:
        it['khulasa'] = _balanced(first)
        return 1
    # مفيش بديل سليم: نسيبها زي ما هي (جملة غريبة أهون من خانة فاضية — كل كارت لازم يبقى فيه «نفهم إيه»)
    if kh:
        it['khulasa'] = _balanced(kh)
    return 0

def clean_text(t):
    if not isinstance(t, str):
        return t
    prev = None
    while prev != t:
        prev = t
        t = html.unescape(t)
    t = TAG.sub(" ", t)
    t = JUNK.sub(" ", t)
    # عزل الأرقام والتواريخ وال percentages عشان تترسم صح في سياق عربي (RTL)
    t = t.replace("\u2066", "").replace("\u2069", "")
    AR_M = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
    def _iso_date(m):
        raw = m.group(1)
        parts = re.split(r"[-/.]", raw)
        try:
            if len(parts[0]) == 4:
                y, mo, d = int(parts[0]), int(parts[1]), int(parts[2])
            else:
                d, mo, y = int(parts[0]), int(parts[1]), int(parts[2])
                if y < 100:
                    y += 2000
            if 1 <= mo <= 12 and 1 <= d <= 31:
                return "%d %s %d" % (d, AR_M[mo - 1], y)
        except Exception:
            pass
        return raw
    t = t.replace("\u2011", "-")
    t = re.sub(r"(?<!\d)(\d{1,4}[-/.]\d{1,2}[-/.]\d{2,4})(?!\d)", _iso_date, t)
    t = re.sub(r"([+-]?\d+(?:[.,]\d+)?\s*%)", "\u2066\\1\u2069", t)
    t = re.sub(r"\s{2,}", " ", t).strip(" ·|—-,")
    t = WS.sub(" ", t).strip()
    return t

def is_english(t):
    if not isinstance(t, str) or len(t) < 12:
        return False
    ar = len(re.findall(r"[\u0600-\u06FF]", t))
    la = len(re.findall(r"[A-Za-z]", t))
    return la >= 8 and (ar + la) and (la / (ar + la)) > 0.5

def is_bad(t):
    return isinstance(t, str) and bool(BAD.search(t))

def clean_item(it):
    """يرجّع العنصر نظيف أو None لو لازم يتشال."""
    if not isinstance(it, dict):
        return it
    for k in ("title", "summary", "khulasa", "dalala"):
        if k in it:
            it[k] = clean_text(it[k]) if isinstance(it[k], str) else it[k]
    src = it.get("source")
    if isinstance(src, str):
        s = src.strip()
        it["source"] = SOURCE_MAP.get(s, SOURCE_MAP.get(s.lower(), s))
    if "title" in it:
        title = it.get("title") or ""
        if not title or BAD_FIELDS.match(title) or is_english(title) or is_bad(title):
            return None
    for k in ("summary", "khulasa", "dalala"):
        v = it.get(k)
        if isinstance(v, str) and (is_english(v) or is_bad(v) or BAD_FIELDS.match(v)):
            it[k] = ""
    return it

def clean_list(items):
    out, dropped = [], 0
    for it in items or []:
        c = clean_item(it)
        if c is None:
            dropped += 1
        else:
            try:
                global FRAG_FIXED
                FRAG_FIXED += fix_fragment(c)
                FRAG_FIXED += ensure_explain(c)
            except Exception:
                pass
            out.append(c)
    return out, dropped

def clean_news(d):
    dropped = 0
    for key in ("items", "breaking", "breaking_manual"):
        if isinstance(d.get(key), list):
            d[key], n = clean_list(d[key])
            dropped += n
    # top3 و digest نسخ من نفس الأخبار — لازم يتنضفوا هم كمان
    t3 = d.get("top3")
    if isinstance(t3, dict):
        for k in list(t3.keys()):
            if isinstance(t3[k], list):
                t3[k], n = clean_list(t3[k])
                dropped += n
    dg = d.get("digest")
    if isinstance(dg, dict):
        for k in list(dg.keys()):
            if isinstance(dg[k], dict):
                c = clean_item(dg[k])
                if c is None:
                    dg.pop(k, None)
                else:
                    dg[k] = c
    return dropped

def clean_file(path):
    if not os.path.exists(path):
        return 0
    d = json.load(open(path, encoding="utf-8"))
    if isinstance(d, dict):
        if "items" in d and isinstance(d["items"], list):
            dropped = clean_news(d)
        else:
            dropped = 0
    elif isinstance(d, list):
        cleaned, dropped = clean_list(d)
        json.dump(cleaned, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return dropped
    json.dump(d, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return dropped

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    total = 0
    for f in ("news.json", "archive.json", "highlights.json", "digest.json"):
        n = clean_file(os.path.join(here, f))
        print(f, "dropped", n)
        total += n
    print("total dropped", total)
