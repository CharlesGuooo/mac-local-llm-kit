import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
FAKE = r"""#!/usr/bin/env python3
import json,sys,time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        if self.path == "/metrics":
            for k,v in (("draft_tokens",10),("accepted_tokens",6),("drafts",2)):
                self.wfile.write(("llamacpp:spec_decode_num_%s_total %s\n" % (k,v*self.server.count)).encode())
            return
        self.wfile.write(b'{"data":[{"id":"glimmer"}],"status":"ok"}')
    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        task = data['messages'][-1]['content']
        replies={"squares":"squares=[i*i for i in range(5)]","Java:":"8","TypeScript:":"12","SQL:":"select count(*) from orders;",
                 "四个汉字":"本地推理","valid JSON":'{"ok":true}', "Remember":"OK","Repeat only":"maple-17"}
        answer=next((v for k,v in replies.items() if k in task),"OK")
        if "--spec-type" in sys.argv:
            self.server.count+=1
            if "probabilistic" in sys.argv: answer="wrong"
        else:
            time.sleep(0.02)
        self.send_response(200)
        self.end_headers()
        obj={"choices":[{"delta":{"content":answer},"finish_reason":"stop"}],"usage":{"prompt_tokens":24,"completion_tokens":12}}
        self.wfile.write(b"data: "+json.dumps(obj).encode()+b"\n\ndata: [DONE]\n\n")
Path.home().joinpath("args").write_text(" ".join(sys.argv))
server=HTTPServer(("127.0.0.1",8080),Handler)
server.count=0
server.serve_forever()
"""


class Service(unittest.TestCase):
    def test_profiles_and_stop(self):
        with tempfile.TemporaryDirectory() as home:
            root = Path(home)/"llm-kit"
            for sub in ("llama-b13559","run","models"):
                (root/sub).mkdir(parents=True)
            server = root/"llama-b13559"/"llama-server"
            server.write_text(FAKE)
            server.chmod(0o755)
            key = root/"run/api.key"
            key.write_text("test-only\n")
            key.chmod(0o600)
            for name in ("Muse-Glimmer-1.5-30B-INT4-Q4_K","mmproj-Muse-Glimmer-1.5-30B-INT4",
                         "dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K"):
                (root/"models"/(name+".gguf")).write_text("fixture")
            def run(name,*args):
                return subprocess.run(["sh",str(KIT/"mac"/(name+".sh")),*args],
                                      env={**os.environ,"HOME":home},capture_output=True,text=True,timeout=15)
            self.assertTrue((KIT/"mac/start.sh").is_file())
            self.assertNotEqual(run("start","invalid").returncode,0)
            for mode,flags,parts in [("check",["off"],["-c 32768","--no-mmproj"]),
                                     ("daily",["C"],["-c 65536","--spec-draft-n-max 7","draft-dflash2"]),
                                     ("long",["F","vision"],["-c 131072","--mmproj ","probabilistic"])]:
                try:
                    result=run("start",mode,*flags)
                    self.assertEqual(result.returncode,0,result.stderr)
                    args=Path(home,"args").read_text()
                    for param in parts:
                        self.assertIn(param,args)
                    self.assertNotIn("test-only",args)
                    self.assertEqual(run("status").returncode,0)
                    self.assertNotEqual(run("start","daily").returncode,0)
                finally:
                    self.assertEqual(run("stop").returncode,0)
            r=subprocess.run([sys.executable,"-B",str(KIT/"tools/calibrate.py"),"--runs","3"],
                             env={**os.environ,"HOME":home},capture_output=True,text=True,timeout=80)
            self.assertEqual(r.returncode,0,r.stderr)
            report=json.loads(next((root/"results").glob("*.json")).read_text())
            self.assertEqual(len(report["results"]),6)
            self.assertIn((root/"run/best-daily").read_text().strip(),["B","C","D"])
            self.assertEqual(report["results"][1]["trials"][0]["acceptance"],0.6)
            self.assertEqual(report["results"][4]["trials"][0]["passed"],0)
            (root/"run/server.pid").write_text(str(os.getpid()))
            self.assertNotEqual(run("stop").returncode,0)
