"""Exercise the Glimmer client without installing it or invoking a model."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

KIT = Path(__file__).resolve().parents[1]
CLIENT = KIT / "opencode"


class OpenCodeProfile(unittest.TestCase):
    def test_install_safety(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            mocks = home/"mocks"
            mocks.mkdir()
            uname = mocks/"uname"
            uname.write_text('#!/bin/sh\ncase "$1" in -m) echo arm64;; *) echo Darwin;; esac\n')
            uname.chmod(0o755)
            path = home/"fixture.zip"
            path.write_bytes(b"invalid archive")
            env = {**os.environ, "HOME":tmp, "PATH":str(mocks)+os.pathsep+os.environ["PATH"]}
            def install():
                return subprocess.run(["sh",CLIENT/"install.sh",path],env=env,capture_output=True,text=True)
            r=install()
            self.assertNotEqual(r.returncode,0)
            self.assertIn("SHA-256",r.stderr)
            self.assertFalse((home/"llm-kit/opencode/bin/opencode").exists())
            existing=home/".local/bin/glimmer-code"
            existing.parent.mkdir(parents=True,exist_ok=True)
            existing.write_text("keep")
            r=install()
            self.assertNotEqual(r.returncode,0)
            self.assertIn("already exists",r.stderr)
            self.assertEqual(existing.read_text(),"keep")

    def test_profile(self):
        cfg = json.loads((CLIENT / "profile/opencode.json").read_text())
        self.assertEqual(cfg["model"], "glimmer-local/glimmer")
        self.assertEqual(cfg["agents"]["title"]["model"], cfg["model"])
        provider, = cfg["providers"].values()
        self.assertEqual(provider["settings"]["baseURL"], "http://127.0.0.1:8080/v1")
        self.assertEqual(list(provider["models"]), ["glimmer"])
        rules = {r["action"]:r["effect"] for r in cfg["permissions"]}
        self.assertEqual((rules["*"], rules["edit"], rules["shell"]), ("deny", "ask", "ask"))
        self.assertEqual(rules["skill"], "allow")
        policies = cfg["policies"]
        for key in ["mcp.use", "plugin.use", "websearch.use", "provider.use", "skill.use"]:
            self.assertIn({"action":key, "effect":"deny", "resource":"*"}, policies)
        allowed = {r["resource"] for r in policies if r["action"]=="skill.use" and r["effect"]=="allow"}
        skills = list((CLIENT/"profile/skills").glob("*/SKILL.md"))
        self.assertEqual({s.parent.name for s in skills}, allowed)
        self.assertEqual(len(skills), 4)
        for s in skills:
            self.assertIn("name: " + s.parent.name + "\n", s.read_text())
            self.assertLess(s.stat().st_size, 800)
        self.assertLess((CLIENT/"profile/AGENTS.md").stat().st_size, 1600)

    def test_launcher(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            project = home/"test repo"
            project.mkdir()
            (project/"AGENTS.md").write_text("Follow project rules")
            root = home/"llm-kit"
            (root/"run").mkdir(parents=True)
            (root/"run/api.key").write_text("only-local-test")
            (root/"run/api.key").chmod(0o600)
            app = root/"opencode/bin/opencode"
            app.parent.mkdir(parents=True)
            (root/"opencode/profile").symlink_to(CLIENT/"profile")
            app.write_text("""#!/bin/sh
test "$GLIMMER_API_KEY" = only-local-test || exit 8
printf '%s\\n' "$OPENCODE_CONFIG_DIR" "$OPENCODE_CONFIG_CONTENT" "$GLIMMER_RULES" "$@"
""")
            app.chmod(0o700)
            def invoke(*args):
                return subprocess.run(["sh",CLIENT/"glimmer-code",*args],cwd=project,env={
                   **os.environ, "HOME":tmp, "OPENCODE_CONFIG_CONTENT":"unexpected override"
                },text=True,capture_output=True)
            self.assertNotEqual(invoke().returncode, 0)
            for mode,ctx in [("check",32768),("daily",65536),("deep",65536),("long",131072)]:
                (root/"run/profile").write_text(f"{mode} {ctx} medium A text\n")
                r=invoke("run","summarize this file")
                self.assertEqual(r.returncode,0,r.stderr)
                config,override,rules,*args=r.stdout.splitlines()
                self.assertEqual(Path(config),root/"opencode/profile")
                self.assertEqual(Path(rules),project/"AGENTS.md")
                self.assertEqual(json.loads(override)["providers"]["glimmer-local"]["models"]["glimmer"]["limit"]["context"],ctx)
                self.assertIn("--standalone",args)
                self.assertEqual(args[-1],"summarize this file")
                self.assertNotIn("only-local-test",r.stdout)
            self.assertNotEqual(invoke("--auto").returncode,0)
            self.assertNotEqual(invoke("run","--auto").returncode,0)
            (root/"run/profile").write_text("daily 1000000 medium A text\n")
            self.assertNotEqual(invoke().returncode,0)
            (root/"run/profile").write_text("daily 65536 medium A text\n")
            (root/"opencode/profile").unlink()
            r = invoke()
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("opencode.json", r.stderr)
