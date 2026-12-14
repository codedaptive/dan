"""_new_target: a target's empty mail counts."""


def _new_target():
    return {"waiting": 0, "held": 0, "delivered_today": 0, "oldest_waiting_ts": None,
            "broadcasts": 0, "oldest_mail_ts": None}
