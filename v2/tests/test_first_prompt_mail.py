"""A start's first prompt: ride-alongs never go alone."""
from codeteam2.first_prompt_mail import first_prompt_mail


def row(mid, ride=0, fresh=0):
    return {"id": mid, "ride": ride, "fresh": fresh}


def test_only_ride_alongs_and_no_fresh_send_nothing():
    for resume in (False, True):
        assert first_prompt_mail([row(1, ride=1), row(2, ride=1)], resume) == []


def test_ride_alongs_go_with_real_mail_when_none_is_fresh():
    rows = [row(1, ride=1), row(2), row(3, ride=1)]
    assert [m["id"] for m in first_prompt_mail(rows, False)] == [1, 2, 3]
