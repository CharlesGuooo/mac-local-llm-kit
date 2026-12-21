#!/usr/bin/env python3
"""Check authentication, alias, token counting, SSE and optional local vision."""
import argparse, base64, json, struct, urllib.error, zlib
from lbench import URL, request, local_key, call

def blue_png():
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    header = struct.pack(">IIBBBBB", 224, 224, 8, 2, 0, 0, 0)
    pixels = (b"\0" + b"\0\0\xff" * 224) * 224
    image = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(image).decode()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", default=URL)
    p.add_argument("--image", action="store_true")
    a = p.parse_args()
    a.model, a.effort, a.api_key = "glimmer", "low", local_key()
    messages = [{"role":"user","content":"请只输出四个汉字：中文成功"}]
    body = {"model":a.model,"messages":messages,"reasoning_effort":a.effort}
    count = "/v1/chat/completions/input_tokens"
    try:
        with request(a.url, count, None, body):
            raise SystemExit("FAIL: unauthenticated request succeeded")
    except urllib.error.HTTPError as e:
        if e.code not in (401,403): raise
    with request(a.url, "/v1/models", a.api_key) as response:
        if not any(x.get("id") == a.model for x in json.load(response)["data"]):
            raise SystemExit("FAIL: expected model alias glimmer")
    with request(a.url, count, a.api_key, body) as response:
        tokens = json.load(response)["input_tokens"]
        if not tokens: raise SystemExit("FAIL: token counting")
    row,text,_ = call(a, messages, 1024)
    if row["finish"] != "stop" or "中文成功" not in text:
        raise SystemExit("FAIL: incomplete or unexpected text response")
    print("PASS auth, alias, input count, Chinese SSE", tokens, row)
    if a.image:
        parts = [{"type":"image_url","image_url":{"url":blue_png()}},
                 {"type":"text","text":"图中唯一的颜色是什么？只回答中文颜色名称。"}]
        row,text,_ = call(a, [{"role":"user","content":parts}], 1024)
        if row["finish"] != "stop" or "蓝" not in text:
            raise SystemExit("FAIL: check server vision mode and projector")
        print("PASS blue PNG", row)

if __name__ == "__main__":
    main()
