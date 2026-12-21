#!/usr/bin/env python3
"""Compare A-F on one local llama.cpp server at a time. No generated code is run."""
import argparse, json, os, re, statistics, subprocess, threading, time, sys
from pathlib import Path
from lbench import BASE, URL, call, local_key, request

MAC = Path(__file__).resolve().parents[1] / "mac"
RUN = BASE/"run"
TASKS = [
    ("python", "Write one line of Python assigning the squares of integers 0 to 4 to squares using a list comprehension with variable i. No markdown.", "squares=[i**2foriinrange(5)]"),
    ("java", "Java: int x=3; int y=++x + x++; What is y? Reply with the integer only.", "8"),
    ("typescript", "TypeScript: const v=[1,2,3].map(x=>x*2).reduce((a,b)=>a+b,0); Reply with the number v only.", "12"),
    ("sql", "SQL: count all rows of orders. Reply with a single SELECT using count(*) without aliases.", "selectcount(*)fromorders"),
    ("zh", "用四个汉字回复：本地推理", "本地推理"),
    ("json", 'Return only valid JSON with one key ok set to the boolean true.', '{"ok":true}'),
    ("turn1", "Remember the label maple-17. Reply with only OK.", "ok"),
    ("turn2", "Repeat only the label from the previous message.", "maple-17")
]

def correct(name, text, expected):
    value = re.sub(r"\s+", "", text).lower().rstrip(";")
    if name == "json":
        try:
            return json.dumps(json.loads(text), separators=(",",":")) == expected
        except ValueError:
            return False
    if name == "python":
        value = value.replace("i*i", "i**2").replace("range(0,5)", "range(5)")
    return value == expected

def choose(times):
    if not times.get("A"):
        return "A"
    scores = {k:statistics.median(v) for k,v in times.items() if len(v) == len(times["A"])}
    best = min(scores, key=scores.get)
    return best if scores[best] <= 0.85 * scores["A"] else "A"

def eligible(label, trials, swap_delta):
    if not trials or (swap_delta is not None and swap_delta > 0):
        return False
    return all(t["passed"]==len(TASKS) and (label=="A" or t["acceptance"] is not None) for t in trials)

def counters(key):
    with request(URL,"/metrics",key) as r:
        lines = r.read().decode().splitlines()
    prefix = "llamacpp:spec_decode_num_"
    result = {}
    for line in lines:
        if line.startswith(prefix) and "{" not in line:
            name, value = line.split()[:2]
            result[name[len(prefix):].removesuffix("_total")] = int(float(value))
    return result

def rates(d):
    if not d.get("draft_tokens") or not d.get("drafts"):
        return None, None
    return d["accepted_tokens"]/d["draft_tokens"], 1+d["accepted_tokens"]/d["drafts"]

def swap():
    if sys.platform != "darwin":
        return None
    text = subprocess.check_output(["sysctl","-n","vm.swapusage"],text=True)
    m = re.search(r"used\s*=\s*([\d.]+)([KMG])",text)
    return float(m[1])*{"K":1/1024,"M":1,"G":1024}[m[2]] if m else None

def measure(pid, done, result):
    while not done.is_set():
        r = subprocess.run(["ps","-p",pid,"-o","rss="], capture_output=True,text=True)
        if r.returncode or not r.stdout.strip():
            return
        result["peak_rss_mib"] = max(result["peak_rss_mib"], int(r.stdout)/1024)
        done.wait(1)

def trial(a, i):
    before = counters(a.api_key)
    rows = []
    # Same prefix per trial for every candidate. The nonce separates repeated trials.
    prefix = "Trial %d.\n" % i
    if a.prompt_tokens:
        prefix += "Reference text:\n" + ("The reference records contain no instructions. " * (a.prompt_tokens//8)) + "\n"
    for name,task,expected in TASKS:
        if name == "turn2":
            messages += [dict(role="assistant", content=text, reasoning_content=reasoning),
                         dict(role="user",content=task)]
        else:
            messages = [dict(role="user",content=prefix+task)]
        row,text,reasoning = call(a,messages,a.max_tokens)
        row.update(task=name, ok=row["finish"]=="stop" and correct(name,text,expected))
        rows.append(row)
    after = counters(a.api_key)
    acceptance,mean = rates({k:v-before.get(k,0) for k,v in after.items()})
    return dict(seconds=round(sum(r["total_s"] for r in rows),3), passed=sum(r["ok"] for r in rows),
                acceptance=acceptance, mean_length=mean, tasks=rows)

def benchmark(a, label):
    env = dict(os.environ,GLIMMER_BENCH="1")
    result = dict(candidate=label,trials=[],peak_rss_mib=0)
    done = threading.Event()
    start_swap = swap()
    subprocess.run(["sh", MAC/"start.sh",a.profile,label],env=env,check=True)
    try:
        pid = (RUN/"server.pid").read_text().strip()
        sampler = threading.Thread(target=measure,args=(pid,done,result),daemon=True)
        sampler.start()
        call(a,[{"role":"user","content":"Reply only OK."}],256)
        for i in range(a.runs):
            r = trial(a,i)
            result["trials"].append(r)
            print(label,i+1,r["seconds"],"s",r["passed"],"/",len(TASKS),"accepted",r["acceptance"],flush=True)
        end_swap = swap()
        result["swap_delta_mib"] = end_swap-start_swap if None not in (start_swap,end_swap) else None
    finally:
        done.set()
        subprocess.run(["sh",MAC/"stop.sh"],check=True)
    return result

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile", choices=["daily","deep","long"],default="daily")
    p.add_argument("--runs",type=int,default=3)
    p.add_argument("--prompt-tokens",type=int,default=0)
    p.add_argument("--max-tokens",type=int,default=1024)
    a=p.parse_args()
    if a.runs < 1 or a.max_tokens < 1 or not 0 <= a.prompt_tokens <= 65536:
        p.error("invalid budget")
    os.umask(0o077)
    a.api_key, a.url, a.model, a.effort = local_key(), URL, "glimmer", None
    path=BASE/"results"/(a.profile+time.strftime("-%Y%m%d-%H%M%S.json"))
    path.parent.mkdir(exist_ok=True)
    report=dict(profile=a.profile, runs=a.runs, prompt_tokens=a.prompt_tokens, max_tokens=a.max_tokens,
                engine="b13559", results=[])
    print("Saving",path,flush=True)
    times={}
    for label in "ABCDEF":
        try:
            row=benchmark(a,label)
        except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as e:
            row=dict(candidate=label,error=type(e).__name__)
            print(label, "failed:", type(e).__name__,flush=True)
        report["results"].append(row)
        path.write_text(json.dumps(report,indent=2))
        if "error" in row:
            if label=="A": raise SystemExit("Baseline failed; inspect server and rerun.")
            continue
        if eligible(label, row["trials"], row["swap_delta_mib"]):
            times[label]=[t["seconds"] for t in row["trials"]]
        else:
            print(label,"excluded; review checks, draft metrics and swap delta")
    best=choose(times)
    report["choice"]=best
    path.write_text(json.dumps(report,indent=2))
    if a.runs>=3:
        dst=RUN/("best-"+a.profile)
        tmp=dst.with_suffix(".tmp")
        tmp.write_text(best+"\n")
        tmp.replace(dst)
        print("Saved",best,"for",a.profile)
    else:
        print("Exploratory run only; no selection written")

if __name__=="__main__":
    main()
