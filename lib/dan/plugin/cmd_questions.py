from .focused_team import focused_team


def cmd_questions(ports, _):
    mf = focused_team(ports)
    if not mf:
        ports.out("No codeteam team for this workspace.")
        ports.clock.sleep(3)
        return
    q = ports.open_team(mf).home / "questions.md"
    if not ports.files.exists(q):
        ports.out(f"No open questions ({q} does not exist).")
        ports.prompt("Enter closes.")
        return
    ports.proc.run(["less", "-R", str(q)], capture="inherit", stdin=None)
