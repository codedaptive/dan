host: object  # set by bin/codeteam-type-all before this file runs: its globals, read at call time


def answer_exit_dialog(rt, t, s, rec, dry_run):
    """Esc (Stay, the key the loop's _close_on sends to cancel an exit); nothing while the loop's record shows a
    stop still pending, or a forced stop (stop_reason "asked") it has answered or left for a person. Returns the
    session's entry for the list of those not reached."""
    name = f"{t.product}/{s.display}"
    if rec.get("stopping_at") and (not rec.get("exit_confirmed") or rec.get("stop_reason") == "asked"):
        return f"{name} (exit dialog: left to the loop)"
    if dry_run:
        print(f"would press Esc on {name}'s exit dialog")
        return f"{name} (exit dialog)"
    try:
        rt.herdr.agent_send_keys(s.agent, "esc")
    except host.HerdrError as e:
        return f"{name} (refused: {e})"
    print(f"pressed Esc (Stay) on {name}'s exit dialog")
    return f"{name} (exit dialog)"

