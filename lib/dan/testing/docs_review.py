"""Drive a docs review through idle, active, and settled ticks."""
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock, create_autospec

from dan.testing import scheduler as loop
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_panes import FakeHerdr, owned
from dan.testing.scheduler_team import FakeTeam
from dan.testing.stagger import Clock


def _queue(jobs, rows, reader_missing):
    queue = create_autospec(jobs, instance=True)
    queue.docs_review_on.side_effect = lambda manifest: jobs.docs_review_on(queue, manifest)
    if reader_missing:
        return SimpleNamespace(docs_review_on=queue.docs_review_on, record_docs_review=queue.record_docs_review)
    queue.docs_landed.return_value = rows
    return queue


def docs_review_scenario(tmp_path, monkeypatch, make_runtime, empty_screen, jobs):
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
        rows = []
        if case in ("setting-off", "reader-missing", "reader-missing-off", "history-skipped"):
            rows.append({"id": 1, "commit": "c0ffee1", "squash": "sq1", "time": "2026-12-01T00:00:00Z"})
        if case == "history-skipped":
            rows.append({"id": 2, "commit": "c0ffee2", "squash": "sq2", "time": "2026-12-02T00:00:00Z"})
        queue = _queue(jobs, rows, case in ("reader-missing", "reader-missing-off"))
        rt.ports = replace(rt.ports, docs_queue=Mock(return_value=queue))
        ctx = SimpleNamespace(key=key, herdr=herdr, store=store, logs=logs, st=st, record=queue.record_docs_review)

        def tick(count=1):
            for _ in range(count):
                rt.docs_review(status, st, clock.now())
                clock.t += 1

        if case == "fix-and-docs":
            st["_docs_review"] = {"high_water": 0}
            rows.extend([
                {"id": 1, "commit": "f1", "squash": "fix-sq", "kind": "fix"},
                {"id": 2, "commit": "c0ffee1", "squash": "sq1", "kind": "docs"},
            ])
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
            rows.append({"id": 3, "commit": "c0ffee3", "squash": "sq3", "time": "2026-12-03T00:00:00Z"})
            tick()
            yield ctx
            return
        if case == "fix-then-docs":
            rows.append({"id": 1, "commit": "f1", "squash": "fix-sq", "time": "2026-12-01T00:00:00Z", "kind": "fix"})
            tick()
            yield ctx
        rows.append({"id": 2 if case == "fix-then-docs" else 1, "commit": "c0ffee1", "squash": "sq1",
                     "time": "2026-12-01T00:00:00Z"})
        if case in ("fix-then-docs", "fix-last"):
            rows[-1]["kind"] = "docs"
        if case == "second-waits":
            rows.append({"id": 2, "commit": "c0ffee2", "squash": "sq2", "time": "2026-12-02T00:00:00Z"})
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
            rows.append({"id": 2, "commit": "f2", "squash": "fix-sq", "time": "2026-12-02T00:00:00Z", "kind": "fix"})
        clock.t += 1
        tick()
        yield ctx

    return scenario
