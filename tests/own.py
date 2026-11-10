#!/opt/homebrew/bin/python3 -u
"""codeteam-own runs a command as its own responsible process and is transparent otherwise; codeteam-land starts every
ssh through it (2026-11-10: the landing runners could not reach alphaLLM). The network effect itself was measured in a
launchd job (decision 305); here: status, stdio, signals, and that the tool uses it."""
import importlib.machinery
import importlib.util
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

HOME = Path(__file__).resolve().parents[1]
OWN = str(HOME / "bin" / "codeteam-own")
fails = 0


def t(label, cond, detail=""):
    global fails
    print(("  PASS " if cond else "  FAIL ") + label + ("" if cond else f"  [{detail}]"))
    fails += not cond


r = subprocess.run([OWN, "/bin/sh", "-c", "cat; echo err >&2; exit 7"], input="in\n", capture_output=True, text=True)
t("the command's status, stdin, stdout and stderr pass through", (r.returncode, r.stdout, r.stderr) == (7, "in\n", "err\n"), r)
r = subprocess.run([OWN, "/no/such/program"], capture_output=True, text=True)
t("a command that cannot start is exit 127 with its name", r.returncode == 127 and "/no/such/program" in r.stderr, r)
p = subprocess.Popen([OWN, "/bin/sh", "-c", "trap 'exit 3' TERM; sleep 30 & wait"])
time.sleep(1)
p.send_signal(signal.SIGTERM)
t("TERM is passed on to the command", p.wait(timeout=10) == 3, p.returncode)
r = subprocess.run([OWN, "/usr/bin/timeout", "1", "sleep", "20"], capture_output=True)
t("a time limit inside it ends the command (exit 124)", r.returncode == 124, r.returncode)

ld = importlib.machinery.SourceFileLoader("cl", str(HOME / "bin" / "codeteam-land"))
sp = importlib.util.spec_from_loader("cl", ld)
cl = importlib.util.module_from_spec(sp)
sys.modules["cl"] = cl
env = os.environ.pop("GIT_SSH_COMMAND", None)
ld.exec_module(cl)
t("git's ssh goes through it, with its time limit and BatchMode",
  os.environ["GIT_SSH_COMMAND"].startswith(OWN + " /usr/bin/timeout 900 ssh ") and "BatchMode=yes" in os.environ["GIT_SSH_COMMAND"],
  os.environ["GIT_SSH_COMMAND"])
seen = []
real = cl.subprocess.run
cl.subprocess.run = lambda cmd, **k: seen.append((cmd, k)) or subprocess.CompletedProcess(cmd, 0, "", "")
try:
    cl.ssh({"host": "alphaLLM"}, "true", timeout=30, input="x")
finally:
    cl.subprocess.run = real
cmd, k = seen[0]
t("the tool's own ssh goes through it, limited inside", cmd[:4] == [OWN, "/usr/bin/timeout", "30", "ssh"] and cmd[-2:] == ["alphaLLM", "true"]
  and k.get("input") == "x" and k.get("timeout") == 90, (cmd, k))
print("all passed" if not fails else f"{fails} failed")
sys.exit(1 if fails else 0)
