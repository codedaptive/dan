# codechi:test zit
import json

import pytest
from dan.buildq.slot.admission import wait_in_queue
from dan.buildq.slot.client import jobs_per_slot
from dan.paths.env_name import env_name


@pytest.mark.parametrize("value, expected", [(None, 4), ("", 4), ("  ", 4), ("3", 3)])
def test_jobs(ports, monkeypatch, value, expected):
    monkeypatch.delitem(ports.env, env_name("CODETEAM_JOBS_PER_SLOT"), raising=False)
    if value is not None:
        monkeypatch.setitem(ports.env, env_name("CODETEAM_JOBS_PER_SLOT"), value)
    jobs = jobs_per_slot(ports.env)
    assert type(jobs) is int
    assert jobs == expected


@pytest.mark.parametrize("name", [env_name("CODETEAM_BUILDQ_TICK"), env_name("CODETEAM_BUILDQ_STALE")])
@pytest.mark.parametrize("value", ["", "  "])
def test_wait_in_queue(ports, monkeypatch, tmp_path, name, value):
    for knob in (env_name("CODETEAM_JOBS_PER_SLOT"), env_name("CODETEAM_BUILDQ_TICK"), env_name("CODETEAM_BUILDQ_STALE")):
        monkeypatch.delitem(ports.env, knob, raising=False)
    monkeypatch.setitem(ports.env, name, value)
    job = tmp_path / "job.json"
    ports.files.write_atomic(job, json.dumps({"state": "running"}))
    assert wait_in_queue(ports, tmp_path, job, 0) is None


def test_ccjin_never_runs_without_admission(ports, monkeypatch):
    from dan.buildq.slot import admission
    from dan.model.errors import QueueUnavailable

    def unavailable(*args, **kwargs):
        raise QueueUnavailable("queue offline")

    monkeypatch.setattr(admission, "write_job", unavailable)
    with pytest.raises(QueueUnavailable) as exc:
        admission.wait_for_turn(ports, "ccjin", ["prove", "--level", "rit"])
    assert str(exc.value) == "build queue unavailable (queue offline); not run"
