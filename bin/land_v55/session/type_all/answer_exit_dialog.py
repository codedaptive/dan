host: object  # set by bin/codeteam-type-all before this file runs: its globals, read at call time


def answer_exit_dialog(rt, t, s, rec, dry_run):
    """Esc (Stay, the key the loop's _close_on sends to cancel an exit); nothing while the loop's record shows a
    stop still pending, or a forced stop (stop_reason "asked") it has answered or left for a person. Before the Esc,
    the loop's identity check (identity_refused) on a copy of rec: a session whose herdr pid and birth do not equal
    its recorded identity, or that has none, gets no key. Returns (the session's entry for the list of those not
    reached, True when that entry is an identity refusal, final for this run)."""
    name = f"{t.product}/{s.display}"
    if rec.get("stopping_at") and (not rec.get("exit_confirmed") or rec.get("stop_reason") == "asked"):
        return f"{name} (exit dialog: left to the loop)", False
    if dry_run:
        print(f"would press Esc on {name}'s exit dialog")
        return f"{name} (exit dialog)", False
    if owner := host.identity_refused(rt, s, dict(rec), "type-all Esc"):
        return f"{name} (refused: {owner})", True
    try:
        rt.herdr.agent_send_keys(s.agent, "esc")
    except host.HerdrError as e:
        return f"{name} (refused: {e})", False
    print(f"pressed Esc (Stay) on {name}'s exit dialog")
    return f"{name} (exit dialog)", False
