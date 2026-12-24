"""codeteam-rt: session runtime. Mail watcher, session registry, hourly idle
tick, worktree sweep, and the process helpers bin/codeteam loads. Spends no
tokens: cron and the sessions' own background watchers run it.

Mail: each session has <mail>/inbox, <mail>/outbox, <mail>/done. A message is
<name>.md in inbox; its reply is outbox/<name>.md; handled messages move to done/.

Registry: JSON at --registry or $CODETEAM_REGISTRY, one entry per session.

Its commands and process helpers share dan.runtime.supervisor."""
import argparse
from pathlib import Path

from dan.program.session import supervisor


def rt(root: Path, argv: list[str]) -> int | None:
    ap = argparse.ArgumentParser(prog="codeteam-rt")
    ap.add_argument("--registry")
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("watch")
    w.add_argument("inbox")
    w.add_argument("--timeout", type=float, default=1800)
    w.add_argument("--interval", type=float, default=20)
    s = sub.add_parser("send")
    s.add_argument("mail")
    s.add_argument("name")
    s.add_argument("text")
    r = sub.add_parser("register")
    r.add_argument("name")
    for k in ("--cwd", "--mail", "--target", "--launch"):
        r.add_argument(k, required=True)
    r.add_argument("--pid", type=int, required=True)
    for k in ("--swt", "--transcript", "--match"):
        r.add_argument(k)
    sub.add_parser("tick")
    sub.add_parser("status")
    sw = sub.add_parser("sweep")
    sw.add_argument("swt")
    sw.add_argument("--mail")
    args = ap.parse_args(argv)
    return getattr(supervisor(), "cmd_" + args.cmd)(args)
