"""Drive a docs review through idle, active, and settled ticks."""
from dataclasses import replace
from types import SimpleNamespace

from dan.testing import scheduler as loop
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_docs_queue import DocsQueueStandIn
from dan.testing.scheduler_panes import FakeHerdr, owned
from dan.testing.scheduler_team import FakeTeam
from dan.testing.stagger import Clock


def docs_review_scenario(tmp_path, monkeypatch, make_runtime, empty_screen, docs_jobs):
    from unittest.mock import Mock

    def scenario(case, land):
        key = "reviewer-b" if case == "custom-seat" else "docs-review"
        names = ["docs-review", "reviewer-b"] if case == "custom-seat" else ["docs-review"]
        team = FakeTeam(tmp_path, names)
        for name in names:
            team.session(name).kind = "staff"
            team.session(name).display = name
        team.t.m = {"land": land, "seats": {"docs_review": "reviewer-b"} if case == "custom-seat" else {}}
        herdr = FakeHerdr({name: "absent" for name in names})
        herdr.screen = empty_screen
        store, clock, logs = FakeStore(), Clock(), []
        st = team.state = {"_docs": {"sentinel": "untouched"}}
        status = {name: "absent" for name in names}
        rt = make_runtime(team, log=logs.append, herdr=herdr, store=store)
        monkeypatch.setattr(loop.clock, "now", clock.now)
        reports = tmp_path / "land" / "docs-review"
        reviewed = "c0ffee0"
        fix_report = reports / f"{reviewed}.md"
        verdicts = {reports / f"{commit}.md": "GOOD" for commit in ("c0ffee1", "c0ffee2", "c0ffee3")}
        verdicts[fix_report] = "FIX"
        queue = DocsQueueStandIn(docs_jobs(verdicts))
        record = Mock(wraps=queue.record_docs_review)
        queue.record_docs_review = record

        if case in ("setting-off", "history-skipped"):
            queue.land_docs(tmp_path, "sq1", "c0ffee1")
        if case == "history-skipped":
            queue.land_docs(tmp_path, "sq2", "c0ffee2")
        if case in ("reader-missing", "reader-missing-off"):
            queue = SimpleNamespace(docs_review_on=queue.docs_review_on, record_docs_review=record)
        rt.ports = replace(rt.ports, docs_queue=Mock(return_value=queue))
        ctx = SimpleNamespace(key=key, herdr=herdr, store=store, logs=logs, st=st, record=record)

        def tick(count=1):
            for _ in range(count):
                rt.docs_review(status, st, clock.now())
                clock.t += 1

        if case == "fix-and-docs":
            st["_docs_review"] = {"high_water": 0}
            queue.land_fix(tmp_path, "fix-sq", "f1", reviewed, fix_report)
            queue.land_docs(tmp_path, "sq1", "c0ffee1")
            tick()
            yield ctx
            return
        tick(2)
        yield ctx
        if case in ("setting-off", "reader-missing", "reader-missing-off"):
            return
        if case == "history-skipped":
            status["docs-review"] = "idle"
            st["docs-review"] = {"first_turn_seen": True, "awaiting_turn": False}
            herdr.births["docs-review"] = 1000.0
            owned(herdr, st, "docs-review")
            tick(2)
            yield ctx
            queue.land_docs(tmp_path, "sq3", "c0ffee3")
            tick()
            yield ctx
            return
        if case == "fix-then-docs":
            queue.land_fix(tmp_path, "fix-sq", "f1", reviewed, fix_report)
            tick()
            yield ctx
        queue.land_docs(tmp_path, "sq1", "c0ffee1")
        if case == "second-waits":
            queue.land_docs(tmp_path, "sq2", "c0ffee2")
        tick(2)
        yield ctx
        status[key] = "idle"
        st[key].update(first_turn_seen=True, awaiting_turn=False)
        owned(herdr, st, key)
        tick()
        yield ctx
        status[key] = "working"
        clock.t += 1
        tick(2)
        yield ctx
        status[key] = "idle"
        st[key]["awaiting_turn"] = False
        clock.t += 1
        tick()
        yield ctx
        if case == "fix-last":
            queue.land_fix(tmp_path, "fix-sq", "f2", reviewed, fix_report)
        clock.t += 1
        tick()
        yield ctx

    return scenario
