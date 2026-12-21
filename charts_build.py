# -*- coding: utf-8 -*-
"""يبني charts/SYM.json لكل سهم من شموع TradingView اليومية (نفس مصدر أسعارنا).

كل ملف: {"sym","src","at","d":[تواريخ],"o","h","l","c","v"} — آخر ٣٠٠ جلسة (سنة تقريبًا).
مفيش أرقام محسوبة: الإغلاقات هي إغلاقات المصدر زي ما هي.
"""
import json, os, sys, random, string, re, time, datetime
import websocket

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "charts")
BARS = 300


def g(n=12):
    return ''.join(random.choice(string.ascii_lowercase) for _ in range(n))


def frame(m, p):
    s = json.dumps({"m": m, "p": p}, separators=(',', ':'))
    return "~m~%d~m~%s" % (len(s), s)


def split_frames(raw):
    out, i = [], 0
    while i < len(raw):
        m = re.match(r"~m~(\d+)~m~", raw[i:])
        if not m:
            j = raw.find("~m~", i + 1)
            if j == -1:
                break
            i = j
            continue
        n = int(m.group(1)); start = i + m.end()
        out.append(raw[start:start + n]); i = start + n
    return out


class TV:
    def __init__(self):
        self.ws = websocket.create_connection(
            "wss://data.tradingview.com/socket.io/websocket",
            header=["Origin: https://www.tradingview.com"], timeout=25)

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass

    def series(self, symbol, bars=BARS, tf="1D"):
        cs = "cs_" + g()
        self.ws.send(frame("set_auth_token", ["unauthorized_user_token"]))
        self.ws.send(frame("chart_create_session", [cs, ""]))
        self.ws.send(frame("resolve_symbol", [cs, "sds_sym_1",
                     "=" + json.dumps({"symbol": symbol, "adjustment": "splits"}, separators=(',', ':'))]))
        self.ws.send(frame("create_series", [cs, "sds_1", "s1", "sds_sym_1", tf, bars, ""]))
        series, t0 = None, time.time()
        while time.time() - t0 < 20:
            raw = self.ws.recv()
            if not raw:
                break
            for part in split_frames(raw):
                if part.startswith("~h~"):
                    self.ws.send("~m~%d~m~%s" % (len(part), part)); continue
                try:
                    msg = json.loads(part)
                except Exception:
                    continue
                m = msg.get("m")
                if m in ("timescale_update", "du"):
                    p = msg.get("p") or []
                    if len(p) > 1 and isinstance(p[1], dict):
                        node = p[1].get("sds_1") or {}
                        if isinstance(node, dict) and node.get("s"):
                            series = node["s"]
                if m == "series_completed":
                    return series
                if m in ("symbol_error", "series_error", "critical_error"):
                    return None
        return series


def to_doc(sym, series):
    rows = []
    for b in series or []:
        v = b.get("v") or []
        if len(v) < 6:
            continue
        rows.append(v)
    if not rows:
        return None
    d = [datetime.datetime.utcfromtimestamp(r[0]).strftime("%Y-%m-%d") for r in rows]
    def col(i, nd=2):
        return [round(float(r[i]), nd) if r[i] is not None else None for r in rows]
    return {"sym": sym, "src": "tradingview EGX (1D, splits)", "bars": len(rows),
            "at": datetime.datetime.now().isoformat(timespec="seconds"),
            "d": d, "o": col(1), "h": col(2), "l": col(3), "c": col(4), "v": col(5, 0)}


def main():
    lst = json.load(open(os.path.join(HERE, "stocks_list.json"), encoding="utf-8")).get("items") or []
    syms = [s.get("sym") for s in lst if s.get("sym")]
    os.makedirs(OUT, exist_ok=True)
    todo = [s for s in syms if not os.path.exists(os.path.join(OUT, s + ".json"))]
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 10 ** 6
    todo = todo[:limit]
    print("symbols", len(syms), "todo", len(todo), flush=True)
    tv, done, fail = None, 0, []
    for i, sym in enumerate(todo):
        try:
            if tv is None:
                tv = TV()
            s = tv.series("EGX:" + sym)
            doc = to_doc(sym, s)
            if not doc:
                fail.append(sym); continue
            json.dump(doc, open(os.path.join(OUT, sym + ".json"), "w", encoding="utf-8"),
                      ensure_ascii=False, separators=(",", ":"))
            done += 1
        except Exception as e:
            fail.append(sym)
            try:
                tv.close()
            except Exception:
                pass
            tv = None
        if done % 25 == 0 and done:
            print("done", done, "fail", len(fail), flush=True)
    if tv:
        tv.close()
    print("written", done, "failed", len(fail), fail[:8], flush=True)


if __name__ == "__main__":
    main()
