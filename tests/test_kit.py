import hashlib, json, os, subprocess, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]


class FakeServer(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"data":[{"id":"glimmer"}]}')

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.seen.append((self.path, data))
        if getattr(self.server, "hold", None):
            self.server.hold.set()
            self.server.release.wait(3)
            return
        if self.headers.get("Authorization") != "Bearer local-test":
            self.send_error(401)
            return
        self.send_response(200)
        self.end_headers()
        if self.path.endswith("input_tokens"):
            self.wfile.write(json.dumps({"input_tokens": self.server.tokens}).encode())
            return
        for field, value in [("reasoning_content", "do not save"), ("content", self.server.reply)]:
            self.wfile.write(b"data: " + json.dumps({"choices": [{"delta": {field: value}}]}).encode() + b"\n\n")
        self.wfile.write(b'data: {"choices":[{"finish_reason":"stop","delta":{}}],"usage":{"prompt_tokens":12,"completion_tokens":8}}\n\ndata: [DONE]\n\n')


class Worker(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name)
        self.dir = self.project / ".worker"
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeServer)
        self.srv.tokens, self.srv.reply, self.srv.seen = 12, "OK", []
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.git("init", "-q")
        (self.project / "calc.py").write_text("x = 1\n")
        (self.project / "test_calc.py").write_text("import unittest, calc\nclass Test(unittest.TestCase):\n def test_x(self): self.assertEqual(calc.x, 2)\n")
        self.git("add", ".")
        self.git("-c", "user.name=test", "-c", "user.email=test@example.org", "commit", "-qm", "fixture")
        self.command = [sys.executable, "-I", str(KIT/"tools/worker.py"), "--repo", str(self.project)]
        subprocess.run(self.command + ["--init"], capture_output=True, check=True)
        key = self.dir / "test-key"
        key.write_text("local-test")
        key.chmod(0o600)
        cfg = json.loads((self.dir / "config.json").read_text())
        cfg.update(base_url="http://127.0.0.1:%d/v1" % self.srv.server_port, api_key_file=str(key))
        (self.dir / "config.json").write_text(json.dumps(cfg))
        (self.dir / "task").write_text("请修复")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.project)

    def invoke(self, *opt):
        return subprocess.run(self.command + ["--task-file", str(self.dir/"task"), "--files", "calc.py", *opt],
                              capture_output=True, text=True, timeout=18)

    def test_budget_before_generation(self):
        self.srv.tokens = 12001
        r = self.invoke("--mode", "read")
        self.assertIn("12001", r.stdout)
        self.assertEqual(r.returncode, 12)
        self.assertEqual([p for p, _ in self.srv.seen], ["/v1/chat/completions/input_tokens"])

    def test_lbench_and_smoke(self):
        self.srv.reply = "中文成功 蓝色"
        run = self.project/"llm-kit/run"
        run.mkdir(parents=True)
        (run/"api.key").write_text("local-test")
        def invoke(script,*args):
            return subprocess.run([sys.executable, str(KIT/"tools"/script),*args,
                       "--url","http://127.0.0.1:%d" % self.srv.server_port],
                       env={**os.environ, "HOME":str(self.project)}, capture_output=True,text=True,timeout=10)
        r = invoke("lbench.py","once","--prompt-tokens","0")
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertIsNotNone(json.loads(r.stdout)["visible_s"])
        self.assertNotIn("do not save",r.stdout)
        r = invoke("smoke_test.py","--image")
        self.assertEqual(r.returncode,0,r.stderr)

    def test_calibration_requests(self):
        sys.path.insert(0,str(KIT/"tools"))
        self.assertTrue((KIT/"tools/calibrate.py").is_file())
        import calibrate
        values = {"draft_tokens": 50, "accepted_tokens": 30, "drafts": 10}
        self.assertEqual(calibrate.rates(values), (0.6,4))
        self.assertEqual(calibrate.rates(dict.fromkeys(values, 0)), (None,None))
        ok = dict(passed=len(calibrate.TASKS), acceptance=0.6)
        self.assertTrue(calibrate.eligible("C", [ok], 0))
        self.assertFalse(calibrate.eligible("C", [ok], 64))
        self.assertFalse(calibrate.eligible("C", [dict(ok, acceptance=None)], 0))
        self.assertFalse(calibrate.eligible("C", [dict(ok, passed=0)], 0))
        self.assertTrue(calibrate.eligible("A", [dict(ok, acceptance=None)], 0))

    def test_edit(self):
        self.srv.reply = "FILE: calc.py\n<<<<<<< SEARCH\nx = 1\n=======\nx = 2\n>>>>>>> REPLACE\nNOTE: fix"
        r = self.invoke("--mode", "edit", "--edit-paths", "calc.py", "--gate", "unit")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.git("diff"), b"")
        self.git("apply", "--check", ".worker/last/patch.diff")
        self.assertEqual(self.srv.seen[-1][1]["model"], "glimmer")
        self.assertEqual(self.srv.seen[-1][1]["max_tokens"], 3072)
        self.assertFalse(list((self.dir / "last").glob("answer-*")))

    def test_guards(self):
        self.assertEqual(self.invoke("--mode","edit","--edit-paths","calc.py","--gate","unknown").returncode,12)
        for p in ("../other", "AGENTS.md"):
            self.assertEqual(self.invoke("--mode", "read", "--files", p).returncode, 12)
        self.assertFalse(self.srv.seen)

    def test_mcp(self):
        with subprocess.Popen(self.command + ["--mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
            def rpc(method, **params):
                print(json.dumps(dict(id=1, method=method, params=params, jsonrpc="2.0")), file=proc.stdin, flush=True)
                return json.loads(proc.stdout.readline())["result"]
            try:
                self.assertIn("tools", rpc("initialize")["capabilities"])
                tool = rpc("tools/list")["tools"][0]
                self.assertEqual(tool["inputSchema"]["properties"]["model"]["enum"], ["glimmer"])
                args = dict(task="read", files=["calc.py"], mode="read", effort="low")
                r = rpc("tools/call", name=tool["name"], arguments=args)
                self.assertFalse(r["isError"])
                self.assertEqual(self.srv.seen[-1][1]["reasoning_effort"], "low")
                self.assertNotIn("do not save", str(r))
                args["files"] = ["AGENTS.md"]
                self.assertTrue(rpc("tools/call",name=tool["name"],arguments=args)["isError"])
            finally:
                proc.stdin.close()

    def test_cancel_and_reuse(self):
        self.srv.hold, self.srv.release = threading.Event(), threading.Event()
        with subprocess.Popen(self.command+["--mcp"], stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as proc:
            def send(**data):
                print(json.dumps(dict(jsonrpc="2.0",**data)),file=proc.stdin,flush=True)
            params = dict(name="run_local_task",arguments=dict(task="read",mode="read",files=["calc.py"]))
            try:
                send(id=1,method="tools/call",params=params)
                self.assertTrue(self.srv.hold.wait(4))
                send(id=2,method="tools/call",params=params)
                self.assertIn("busy",proc.stdout.readline())
                send(method="notifications/cancelled",params={"requestId":1})
                self.srv.hold = None
                self.srv.release.set()
                import time
                path = self.dir/"last/block.txt"
                for _ in range(80):
                    if path.exists() and "cancelled" in path.read_text(): break
                    time.sleep(0.05)
                self.assertIn("cancelled", path.read_text())
                send(id=3,method="tools/call",params=params)
                reply = json.loads(proc.stdout.readline())
                self.assertEqual(reply["id"], 3)
                self.assertFalse(reply["result"]["isError"])
            finally:
                self.srv.release.set()
                proc.stdin.close()


class Download(unittest.TestCase):
    def test_offline_merge_and_invalid_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root/"source"/"fixture"
            src.mkdir(parents=True)
            kit = root/"kit"
            (kit/"mac").mkdir(parents=True)
            (kit/"mac/fetch.sh").write_bytes((KIT/"mac/fetch.sh").read_bytes())
            fixed = kit/"manifests"/"fixture"
            fixed.mkdir(parents=True)
            rows = []
            for n, part in enumerate([b"one",b"two"],1):
                name = f"demo.part{n:03d}"
                (src/name).write_bytes(part)
                rows.append(f"asset\t{name}\t3\t{hashlib.sha256(part).hexdigest()}")
            rows.append(f"file\tdemo\t6\t{hashlib.sha256(b'onetwo').hexdigest()}\t2")
            for path in (fixed,src):
                (path/"MANIFEST.tsv").write_text("\n".join(rows)+"\n")
            def run():
                return subprocess.run(["sh",str(kit/"mac/fetch.sh"),"fixture",str(root/"out")],
                                      env={**os.environ,"HOME":td,"KIT_ASSETS":str(src.parent),"KIT_REPO":"invalid"},
                                      capture_output=True,timeout=6)
            self.assertIn(b"KIT_ASSETS",(kit/"mac/fetch.sh").read_bytes())
            self.assertEqual(run().returncode,0)
            self.assertEqual((root/"out/demo").read_bytes(),b"onetwo")
            self.assertEqual(run().returncode,0)
            (root/"out/demo").unlink()
            (src/"demo.part002").write_bytes(b"bad")
            self.assertNotEqual(run().returncode,0)
            self.assertFalse((root/"out/demo").exists())
            (src/"MANIFEST.tsv").write_text("corrupted\n")
            self.assertNotEqual(run().returncode,0)


class Bench(unittest.TestCase):
    def test_selection(self):
        sys.path.insert(0,str(KIT/"tools"))
        self.assertTrue((KIT/"tools/calibrate.py").is_file())
        import calibrate
        times={"A":[100,100,100],"B":[90,90,90],"C":[83,80,89]}
        self.assertEqual(calibrate.choose(times),"C")
        times["C"]=[60,100,99]
        self.assertEqual(calibrate.choose(times),"A")
