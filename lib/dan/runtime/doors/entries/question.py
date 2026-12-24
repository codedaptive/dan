"""codeteam-question: the one way a question for Bob enters or leaves a team's questions.md.

  codeteam-question MANIFEST ask --id ID --problem TEXT [--option TEXT --option TEXT ...] [--pick TEXT]
                                 [--detail PATH]
  codeteam-question MANIFEST answered ID "Bob's answer"
  codeteam-question MANIFEST withdraw ID --reason TEXT
  codeteam-question MANIFEST list
  codeteam-question MANIFEST check

Bob, 2026-11-09: "The status bar is LAW: it must always show exactly the number of questions I owe you answers for."
The status bar (codeteam-statusline) counts the lines this tool writes and nothing else. A question is one line,
short: either one plain sentence saying what the team will do if Bob does not answer (a pick, if given, is the default
the team takes), or a problem ending in the question with two or more options and, optionally, the asker's pick.
The tool does not judge what a plain sentence says, so the asker keeps out what is not a question: a notice, a report,
a thing that waits on something else, a question already answered. `answered` or `withdraw` takes a line out the
moment it stops being one (it is kept in questions-closed.md beside the file, so nothing is lost).
Who may write: the team's designers; the team's Director (an assistant with agent = "director"); the orchestrator in a team with no designer; a person at a terminal.
Exit codes: 0 done; 1 check found lines that are not questions; 2 refused.
"""
import argparse
import datetime as dt
import fcntl
import os
import re
from pathlib import Path
from dan.manifest import reader
from dan.paths.env_name import env_name

FORM = re.compile(r"^- ([A-Za-z0-9._-]+) \| ")

from dan.program.session import runtime_ports
from dan.runtime.may_ask import may_ask
from dan.runtime.question import Question


def question(root: Path, argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="codeteam-question", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifest")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("ask")
    p.add_argument("--id", required=True); p.add_argument("--problem", required=True)
    p.add_argument("--option", action="append", default=[]); p.add_argument("--pick")
    p.add_argument("--detail")
    p = sub.add_parser("answered"); p.add_argument("id"); p.add_argument("answer")
    p = sub.add_parser("withdraw"); p.add_argument("id"); p.add_argument("--reason", required=True)
    sub.add_parser("list"); sub.add_parser("check")
    a = ap.parse_args(argv)
    mpath = Path(a.manifest)
    if not mpath.exists() and not mpath.suffix:
        mpath = root / "teams" / f"{a.manifest}.toml"
    m = reader.loads(mpath.read_text())
    team_root = Path(os.path.expanduser(m.get("worktree_root") or f"~/devlop/team-{mpath.stem}"))
    qf, closed = team_root / "team" / "questions.md", team_root / "team" / "questions-closed.md"
    me = os.environ.get(env_name("CODETEAM_SESSION"), "")
    designers = [x.get("name") for x in m.get("assistants", []) if x.get("role") == "designer"]
    lines = qf.read_text().splitlines() if qf.exists() else ["# Open questions for the user", ""]
    entries = [(i, FORM.match(l).group(1)) for i, l in enumerate(lines) if FORM.match(l)]
    other = [l for l in lines if l.startswith("- ") and not FORM.match(l)]
    if a.cmd == "list":
        for i, _ in entries:
            print(lines[i])
        print(f"{len(entries)} open question{'s' if len(entries) != 1 else ''} for the user"
              + (f"; {len(other)} other line(s) not in question form (codeteam-question {a.manifest} check)" if other else ""))
        return 0
    if a.cmd == "check":
        for l in other:
            print(f"not a question in form: {l[:160]}")
        print(f"{len(entries)} in form, {len(other)} not")
        return 1 if other else 0
    questions = Question(runtime_ports())
    if not may_ask(m, me):
        questions.die(f"{me} does not keep the questions file; send the question to {' or '.join(designers) or 'the orchestrator'}")
    qf.parent.mkdir(parents=True, exist_ok=True)
    with open(qf.with_suffix(".lock"), "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        lines = qf.read_text().splitlines() if qf.exists() else ["# Open questions for the user", ""]
        ids = {FORM.match(l).group(1): i for i, l in enumerate(lines) if FORM.match(l)}
        today = dt.date.today().isoformat()
        if a.cmd == "ask":
            if not re.fullmatch(r"[A-Za-z0-9._-]+", a.id):
                questions.die("the id is letters, digits, '.', '_' and '-' only")
            if a.id in ids or (closed.exists() and re.search(rf"^- {re.escape(a.id)} \| ", closed.read_text(), re.M)):
                questions.die(f"{a.id} is already used")
            if len(a.option) == 1:
                questions.die("a question gives at least two options (--option twice or more)")
            lines.append(questions.ask_line(a, today, me))
            print(f"{a.id}: asked; the status bar now shows {len(ids) + 1}")
        else:
            if a.id not in ids:
                questions.die(f"no open question {a.id}")
            line = lines.pop(ids[a.id])
            how = f"answered: {' '.join(a.answer.split())}" if a.cmd == "answered" else f"withdrawn: {' '.join(a.reason.split())}"
            with open(closed, "a") as f:
                f.write(f"{line} | {today} {how}\n")
            print(f"{a.id}: {a.cmd}; the status bar now shows {len(ids) - 1}")
        tmp = qf.with_suffix(".tmp")
        tmp.write_text("\n".join(lines).rstrip("\n") + "\n")
        os.replace(tmp, qf)
    return 0
