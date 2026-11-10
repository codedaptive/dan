#!/opt/homebrew/bin/python3 -u
"""codeteam-own accepts ssh, optionally under timeout, and codeteam-land starts its ssh through it. The network
 effect was measured in a launchd job (decision 305); here: command validation, status, stdio, TERM forwarding,
 timeout, and that the tool uses it."""
import contextlib
import importlib.machinery
import importlib.util
import io
import os
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HOME = Path(__file__).resolve().parents[1]
OWN = str(HOME / "bin" / "codeteam-own")
fails = 0


def t(label, cond, detail=""):
    global fails
    print(("  PASS " if cond else "  FAIL ") + label + ("" if cond else f"  [{detail}]"))
    fails += not cond


ld = importlib.machinery.SourceFileLoader("own", OWN)
sp = importlib.util.spec_from_loader("own", ld)
own = importlib.util.module_from_spec(sp)
ld.exec_module(own)
refused = getattr(own, "refused", None)

cases = [
    ("allows ssh with arguments", ["ssh", "h", "true"], None),
    ("allows an absolute ssh path", ["/usr/bin/ssh", "h"], None),
    ("allows an arbitrary path ending in ssh", ["/tmp/x/ssh"], None),
    ("allows timeout wrapping ssh", ["/usr/bin/timeout", "900", "ssh", "-o", "BatchMode=yes", "h"], None),
    ("allows timeout wrapping an absolute ssh path", ["/usr/bin/timeout", "30", "/usr/bin/ssh", "h"], None),
    ("refuses a non-ssh program", ["/bin/sh", "-c", "x"], "/bin/sh"),
    ("refuses a non-ssh program wrapped in timeout", ["/usr/bin/timeout", "5", "/bin/sh"], "/bin/sh"),
    ("refuses timeout without a duration or command", ["/usr/bin/timeout"], ""),
    ("refuses timeout without a command", ["/usr/bin/timeout", "5"], ""),
    ("refuses a path whose basename only contains ssh", ["/x/myssh"], "/x/myssh"),
    ("refuses sshd", ["sshd"], "sshd"),
    ("refuses timeout without its required absolute path", ["timeout", "5", "ssh"], "timeout"),
    ("refuses an option in place of the timeout duration", ["/usr/bin/timeout", "-k", "5", "ssh"], ""),
    ("refuses an empty command", [], ""),
]
for label, argv, expected in cases:
    if refused is None:
        t(label, False, "refused API is missing")
        continue
    result = refused(argv)
    if expected is None:
        t(label, result is None, result)
    else:
        t(label, isinstance(result, str) and bool(result) and expected in result, result)

for duration in ("0", "1", "900", "1.5", "1s", "2m", "3h", "4d", "0.25s"):
    result = refused(["/usr/bin/timeout", duration, "ssh"])
    t(f"allows duration {duration!r}", result is None, result)
for duration in ("", "-k", "-1", "+1", ".5", "1.", "1ms", "1e2", "1S", " 1", "1\n"):
    result = refused(["/usr/bin/timeout", duration, "ssh"])
    t(f"refuses duration {duration!r}", isinstance(result, str) and "/usr/bin/timeout" in result, result)
for argv in (["/usr/bin/timeout"], ["/usr/bin/timeout", "5"]):
    result = refused(argv)
    t(f"missing timeout command is named for {argv!r}",
      isinstance(result, str) and "/usr/bin/timeout" in result and "no command" in result, result)

for argv, name in ((["/bin/sh"], "/bin/sh"),
                   (["/usr/bin/timeout", "5", "/bin/sh"], "/bin/sh"),
                   (["/usr/bin/timeout"], "/usr/bin/timeout"), ([], "no command")):
    stderr = io.StringIO()
    with patch.object(own.ctypes, "CDLL") as setup, patch.object(own.os, "execvp") as execute:
        with contextlib.redirect_stderr(stderr):
            code = own.main(argv)
        t(f"main refuses {argv!r} before setup or exec",
          code == 2 and name in stderr.getvalue() and "only ssh" in stderr.getvalue()
          and not setup.called and not execute.called, (code, stderr.getvalue()))

stubdir = Path(tempfile.mkdtemp())
try:
    stub = stubdir / "ssh"
    stub.write_text("""#!/bin/sh
case "$1" in
    stdio)
        cat
        printf 'err\\n' >&2
        exit 7
        ;;
    term)
        sleep 30 &
        child=$!
        trap 'kill "$child"; wait "$child"; exit 3' TERM
        printf 'ready\\n'
        wait "$child"
        ;;
    timeout)
        exec sleep 20
        ;;
    *) exit 99 ;;
esac
""")
    stub.chmod(0o755)
    stubenv = dict(os.environ, PATH=str(stubdir) + os.pathsep + os.environ.get("PATH", ""))
    r = subprocess.run([OWN, "ssh", "stdio"], input="in\n", capture_output=True, text=True, env=stubenv)
    t("the command's status, stdin, stdout and stderr pass through", (r.returncode, r.stdout, r.stderr) == (7, "in\n", "err\n"), r)
    r = subprocess.run([OWN, str(stub), "stdio"], input="in\n", capture_output=True, text=True, env=stubenv)
    t("an absolute ssh path passes status and stdio through", (r.returncode, r.stdout, r.stderr) == (7, "in\n", "err\n"), r)
    r = subprocess.run([OWN, "/no/such/dir/ssh"], capture_output=True, text=True, env=stubenv)
    t("a command that cannot start is exit 127 with its name", r.returncode == 127 and "/no/such/dir/ssh" in r.stderr, r)
    p = subprocess.Popen([OWN, "ssh", "term"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=stubenv)
    try:
        t("the ssh stub is ready for TERM", p.stdout.readline() == "ready\n")
        p.send_signal(signal.SIGTERM)
        t("TERM is passed on to the command", p.wait(timeout=10) == 3, p.returncode)
    finally:
        if p.poll() is None:
            p.terminate()
            p.wait(timeout=10)
        p.stdout.close()
        p.stderr.close()
    r = subprocess.run([OWN, "/usr/bin/timeout", "1", "ssh", "timeout"], capture_output=True, env=stubenv)
    t("a time limit inside it ends the command (exit 124)", r.returncode == 124, r.returncode)

    marker = stubdir / "marker"
    touch = f"touch {shlex.quote(str(marker))}"
    for argv, name in ((["/bin/sh", "-c", touch], "/bin/sh"),
                       (["/usr/bin/timeout", "5", "/bin/sh", "-c", touch], "/bin/sh"),
                       (["/usr/bin/timeout"], "/usr/bin/timeout")):
        r = subprocess.run([OWN, *argv], capture_output=True, text=True, env=stubenv)
        t(f"refuses {argv!r} without starting it",
          r.returncode == 2 and name in r.stderr and not marker.exists(), r)
finally:
    shutil.rmtree(stubdir)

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
