import re


def _assert_waits(jobs, result, wait, tickets):
    waits = [job for job in jobs if job[:2] == ["job", "wait-all"]]
    assert not any(job[:2] == ["job", "wait"] for job in jobs)
    if tickets:
        assert len(waits) == 1
        assert waits[0][:3] == ["job", "wait-all", "--since"]
        assert re.fullmatch(r"[0-9]+", waits[0][3])
        assert waits[0][4:] == ["--max", wait, *tickets]
        assert "WAITING: zone-tool job wait" not in result.stdout.split("WAIT-ALL-CALLED")[0]
        assert "WAIT-ALL-CALLED" in result.stdout
    else:
        assert waits == []
