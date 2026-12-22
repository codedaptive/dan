from dan.model.history import JoinResult

_LANDED = {"joined": "joined", "rebased": "moved"}


def join_status(answer, base):
    outcome = answer.get("outcome")
    status = _LANDED.get(outcome, "not-joined")
    if outcome == "joined":
        if "request_from" in answer:
            if answer["from"] == answer["to"]:
                status = "not-joined"
        elif base is not None and answer.get("request_tip") == base:
            status = "not-joined"
    return JoinResult(status, {}, outcome=outcome, message="\n".join(answer.get("lines") or ()) or None)
