host: object  # set by bin/codeteam-type-all before this file runs: its globals, read at call time


def answer_exit_dialog(rt, t, s, rec, dry_run):
    """Esc (Stay, the key the loop's _close_on sends to cancel an exit) to a session with no stop record; nothing
    while the loop's record shows a stop (stopping_at set): the loop answers that dialog itself. Returns the
    session's entry for the list of those not reached."""
    name = f"{t.product}/{s.display}"
    if rec.get("stopping_at"):
        return f"{name} (exit dialog: the loop is answering it)"
    if dry_run:
        print(f"would press Esc on {name}'s exit dialog")
        return f"{name} (exit dialog)"
    try:
        rt.herdr.agent_send_keys(s.agent, "esc")
    except host.HerdrError as e:
        return f"{name} (refused: {e})"
    print(f"pressed Esc (Stay) on {name}'s exit dialog")
    return f"{name} (exit dialog)"

