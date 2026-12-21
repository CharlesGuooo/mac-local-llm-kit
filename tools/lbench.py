#!/usr/bin/env python3
# 用法见 docs/04-benchmark.md。只连接本机服务。
import argparse, json, statistics as st, time, urllib.request as u, uuid
from pathlib import Path
from urllib.parse import urlsplit

BASE = Path.home() / "llm-kit"
URL = "http://127.0.0.1:8080"

class NoRedirect(u.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def request(url, path, key, body=None):
    target = urlsplit(url)
    if target.scheme != "http" or target.hostname not in ("127.0.0.1", "localhost"):
        raise ValueError("only local HTTP endpoints are allowed")
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    data = json.dumps(body).encode() if body is not None else None
    req = u.Request(url.rstrip("/") + path, data, headers)
    return u.build_opener(u.ProxyHandler({}), NoRedirect()).open(req, timeout=1800)

def local_key():
    return (BASE / "run/api.key").read_text().strip()

TXT = ("Unified memory bandwidth limits how fast a dense model can read its weights for each token. "
       "Prompt caches keep attention state so that later turns only process new tokens. ") 

def doc(tokens):                 # 约 4.42 字符/token,只用来凑长度,真实值看服务器返回的 prompt_tokens
    return uuid.uuid4().hex + " " + (TXT * (int(tokens * 4.42 / len(TXT)) + 1))

def call(a, messages, max_tokens):
    body = {"messages": messages, "max_tokens": max_tokens, "stream": True,
            "stream_options": {"include_usage": True}}
    if a.model: body["model"] = a.model
    if a.effort: body["reasoning_effort"] = a.effort
    t0 = time.monotonic()
    t1 = t2 = visible = None
    text = rsn = ""
    usage = {}
    tim = {}
    finish = None
    with request(a.url, "/v1/chat/completions", a.api_key, body) as r:
        for line in r:
            if not line.startswith(b"data: ") or line.startswith(b"data: [DONE]"): continue
            j = json.loads(line[6:])
            if j.get("error"): raise RuntimeError("server reported a streaming error")
            usage = j.get("usage") or usage; tim = j.get("timings") or tim
            for c in j.get("choices", []):
                d = c.get("delta", {}); finish = c.get("finish_reason") or finish
                piece = d.get("content") or ""; think = d.get("reasoning_content") or d.get("reasoning") or ""
                if piece or think:
                    t2 = time.monotonic()
                    t1 = t1 or t2
                    if piece.strip() and visible is None: visible = t2
                    text += piece
                    rsn += think
    if not t1 or not finish: raise RuntimeError("incomplete event stream")
    ptok = usage.get("prompt_tokens", 0); ctok = (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
    gen = usage.get("completion_tokens", tim.get("predicted_n", 0))
    if "cache_n" in tim: ctok = tim["cache_n"]
    reproc = tim.get("prompt_n", ptok - (ctok or 0))
    res = dict(prompt_tokens=ptok, reprocessed=reproc, cached_tokens=ctok, gen=gen, finish=finish,
               ttft_s=round(t1-t0, 3), visible_s=round(visible-t0, 3) if visible else None,
               total_s=round(time.monotonic()-t0, 3),
               prefill=round(tim.get("prompt_per_second") or reproc/max(t1-t0, 0.001), 2),
               decode=round(tim.get("predicted_per_second") or max(0,gen-1)/max(t2-t1, 0.001), 2))
    return res, text, rsn

def once(a):
    q = doc(a.prompt_tokens) + "\n\n" + a.ask if a.prompt_tokens else a.ask   # 0 = 不加填充文本
    res, _, _ = call(a, [{"role": "user", "content": q}], a.max_tokens)
    print(json.dumps(res))
    return res

def soak(a):
    start = time.time(); rows = []
    while time.time() - start < a.minutes * 60:
        r = once(a); r["t"] = time.time() - start; rows.append(r)
    w = min(5 * 60, a.minutes * 60 / 4)
    first = [r["decode"] for r in rows if r["t"] <= w] or [rows[0]["decode"]]
    last = [r["decode"] for r in rows if r["t"] >= a.minutes * 60 - w] or [rows[-1]["decode"]]
    print("first5min", st.mean(first), "last5min", st.mean(last), "ratio", round(st.mean(last) / max(st.mean(first), 0.001), 3))

def turns(a):
    msgs = [{"role": "user", "content": doc(a.prompt_tokens) + "\n\nRead this. Reply with one short sentence."}]
    rows = []
    for i in range(a.turns):
        if a.edit_turn == i: msgs[0]["content"] = "x" + msgs[0]["content"]   # 模拟改动很早的历史
        r, text, rsn = call(a, msgs, a.max_tokens)
        print(json.dumps(dict(turn=i, **r))); rows.append(r["reprocessed"])
        m = {"role": "assistant", "content": text}
        if rsn and not a.drop_reasoning: m["reasoning_content"] = rsn         # 回传思考内容才能保住前缀
        msgs += [m, {"role": "user", "content": f"Turn {i}: add one more short sentence."}]
    print("median reprocessed after turn 0:", st.median(rows[1:]) if len(rows) > 1 else None)

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["once", "soak", "turns"])
    p.add_argument("--url", default=URL); p.add_argument("--model", default="glimmer"); p.add_argument("--effort")
    p.add_argument("--prompt-tokens", type=int, default=1000); p.add_argument("--max-tokens", type=int, default=1895)
    p.add_argument("--ask", default="Explain, in detail and in prose, how memory bandwidth and caching shape local inference.")
    p.add_argument("--minutes", type=float, default=20); p.add_argument("--turns", type=int, default=10)
    p.add_argument("--edit-turn", type=int, default=-1); p.add_argument("--drop-reasoning", action="store_true")
    a = p.parse_args()
    a.api_key = local_key()
    {"once": once, "soak": soak, "turns": turns}[a.mode](a)
