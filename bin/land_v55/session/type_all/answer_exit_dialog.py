host: object  # set by bin/codeteam-type-all before this file runs: its globals, read at call time


def answer_exit_dialog(rt, t, s, rec, dry_run):
    """Esc (Stay) on a session's exit dialog, the key the loop's _close_on sends to cancel an exit; nothing while
    the loop is force-ending the session (its stop_reason "asked"), since Stay would undo the loop's choice.
    Returns the session's entry for the list of those not reached."""
    name = f"{t.product}/{s.display}"
    if rec.get("stopping_at") and not rec.get("exit_confirmed") and rec.get("stop_reason") == "asked":
        return f"{name} (exit dialog: the loop is ending it)"
    if dry_run:
        print(f"would press Esc on {name}'s exit dialog")
        return f"{name} (exit dialog)"
    try:
        rt.herdr.agent_send_keys(s.agent, "esc")
    except host.HerdrError as e:
        return f"{name} (refused: {e})"
    print(f"pressed Esc (Stay) on {name}'s exit dialog")
    return f"{name} (exit dialog)"

