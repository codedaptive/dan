#!/usr/bin/env python3
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

_WUJI = os.environ.get("SAVE_PUSH_STANDIN_WUJI", "ccwuji")
_EXIT = {"pushed": 0, "already-pushed": 0, "no-remote": 2, "remote-diverged": 3,
         "push-refused": 3, "remote-unreachable": 5, "push-failed": 5, "check-mismatch": 5}


def _git(*args, check=True, env=None):
    return subprocess.run(["git", *args], capture_output=True, text=True, errors="surrogateescape",
                          check=check, env=env)


def _init(args):
    index = args.index("--checkpoint-remote")
    name = args[index + 1]
    del args[index:index + 2]
    result = subprocess.run([_WUJI, *args], stdout=subprocess.PIPE)
    if not result.returncode and ("--json" not in args or json.loads(result.stdout)["ok"]):
        _git("config", "--local", "wuji.checkpointRemote", name)
    sys.stdout.buffer.write(result.stdout)
    return result.returncode


def _finish(answer, outcome, reason=None):
    code = _EXIT[outcome]
    print(json.dumps({**answer, "ok": code == 0, "exit": code, "outcome": outcome,
                      "reason": reason, "lines": [reason] if reason else []}))
    raise SystemExit(code)


def _read_remote(answer):
    result = _git("ls-remote", "--refs", answer["remote"], answer["ref"], check=False)
    if result.returncode:
        answer["remote_commit"] = None
        _finish(answer, "remote-unreachable", result.stderr.strip())
    answer["remote_commit"] = result.stdout.split()[0] if result.stdout else None
    return answer["remote_commit"]


def _unsaved():
    entries = iter(_git("status", "--porcelain", "-z", "--untracked-files=all").stdout.split("\0")[:-1])
    paths = []
    for entry in entries:
        paths.append(entry[3:])
        if set(entry[:2]) & {"R", "C"}:
            next(entries)
    return paths


def _push_error(stderr):
    hooks, lines = set(), []
    for line in stderr.splitlines():
        if line.startswith('remote: {"event":'):
            continue
        if not line.startswith('{"event":'):
            lines.append(line)
            continue
        event = json.loads(line)
        child = (event["sid"], event.get("child_id"))
        if event.get("hook_name") == "pre-push":
            hooks.add(child)
        if event["event"] == "child_exit" and child in hooks and event["code"]:
            return "push-refused", "pre-push hook declined"
    message = "\n".join(lines)
    refused = any(text in message for text in ("remote rejected", "hook declined"))
    return "push-refused" if refused else "push-failed", message


def _push(answer):
    remote, ref, commit = answer["remote"], answer["ref"], answer["commit"]
    checked = Path(_git("rev-parse", "--git-dir").stdout.strip()) / "wuji-save-push-checked"
    tip = _read_remote(answer)
    if tip == commit:
        _finish(answer, "already-pushed")
    flags = []
    if tip and _git("merge-base", "--is-ancestor", tip, commit, check=False).returncode:
        if not checked.exists() or checked.read_text().strip() != tip:
            _finish(answer, "remote-diverged", "Remote tip is neither an ancestor nor the last checked commit")
        flags.append(f"--force-with-lease={ref}:{tip}")
    result = _git("push", *flags, remote, f"{commit}:{ref}", check=False,
                  env={**os.environ, "GIT_TRACE2_EVENT": "2"})
    if result.returncode:
        _finish(answer, *_push_error(result.stderr))
    if _read_remote(answer) != commit:
        _finish(answer, "check-mismatch", "Remote tip differs after push")
    checked.write_text(commit + "\n")
    _finish(answer, "pushed")


def _save_push(args):
    if pidfile := os.environ.get("SAVE_PUSH_STANDIN_HANG"):
        Path(pidfile).write_text(str(os.getpid()))
        time.sleep(3600)
    branch = _git("symbolic-ref", "--short", "HEAD").stdout.strip()
    remote = _git("config", "--get", "wuji.checkpointRemote", check=False).stdout.strip()
    answer = {"verb": "save-push", "saved": [], "commit": None, "kept": None, "remote": None,
              "ref": f"refs/heads/{branch}", "remote_commit": None, "unsaved": []}
    if not remote or _git("remote", "get-url", remote, check=False).returncode:
        _finish(answer, "no-remote", "No checkpoint remote configured")
    if args and args[0] not in ("--json", "--path"):
        if "--json" not in args:
            args.append("--json")
        result = subprocess.run([_WUJI, "save", *args], stdout=subprocess.PIPE)
        saved = json.loads(result.stdout)
        if not saved["ok"]:
            print(json.dumps({**saved, "verb": "save-push", "kept": None, "saved": [], "commit": None,
                              "remote": None, "ref": None, "remote_commit": None, "unsaved": None, "reason": None}))
            raise SystemExit(result.returncode)
        answer["saved"] = saved["saved"]
    commit = _git("rev-parse", "HEAD").stdout.strip()
    _push({**answer, "commit": commit, "remote": remote, "unsaved": _unsaved()})


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["save-push"]:
        _save_push(args[1:])
    if args[:1] == ["init"] and "--checkpoint-remote" in args:
        sys.exit(_init(args))
    os.execv(shutil.which(_WUJI) or _WUJI, [_WUJI, *args])
