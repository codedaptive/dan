"""The questions.md line an `ask` writes: id, date and asker, the problem, then the options, pick and detail when
given. A problem with options must end in a question mark."""
host: object  # set by bin/codeteam-question before this file runs: its globals, read at call time


def ask_line(a, today: str, me: str) -> str:
    line = f"- {a.id} | {today} {me or 'Bob'} | {host.one_line(a.problem, 'problem')}"
    if a.option:
        if not line.endswith("?"):
            host.die("the problem ends with the question itself, and a question mark")
        line += " | Options: " + "; ".join(f"({chr(97 + n)}) {host.one_line(o, 'option')}" for n, o in enumerate(a.option))
    if a.pick is not None:
        line += f" | Recommend: {host.one_line(a.pick, 'pick')}"
    if a.detail:
        line += f" | Detail: {' '.join(a.detail.split())}"
    return line
