"""G8 keeps the review read and the publish in one approvals-lock holding."""
import importlib
import json
from contextlib import contextmanager
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_integration_g8_window", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize("entry", ["landing", "batch"])
@pytest.mark.parametrize("path", ["published", "unapproved", "publish-refused"])
def test_g8_approvals_window(tmp_path, monkeypatch, entry, path):
    with setup.v55_team(tmp_path, cl) as team:
        base = setup.git_out(team.repo, "rev-parse", "main")
        member = {"change_id": "change", "zone": "app", "commit": base, "position": base,
                  "base": base, "changed": []}
        rec = member if entry == "landing" else {"base": base, "time": "now", "batch": [member]}
        (team.dir / cl.POSITIONS_FILE).write_text(json.dumps({"refs": {"refs/heads/main": base}}))
        (team.dir / cl.LANDING_FILE).write_text("{}")
        cl.save_approval(team, "app", base, "review", None)
        team.notify = Mock()
        team.zone_moves_after_lock = []
        if path == "unapproved":
            (team.dir / "withdrawn").mkdir()
            (team.dir / "withdrawn" / "change.json").write_text("{}")

        events = []
        holding = None
        entries = 0
        nested = False

        @contextmanager
        def recording_lock(_team):
            nonlocal holding, entries
            if nested:
                yield
                return
            entries += 1
            holding = entries
            events.append(("enter", holding))
            try:
                yield
            finally:
                events.append(("exit", holding))
                holding = None

        def observe(name, fn):
            def wrapper(*args, **kwargs):
                if not nested:
                    events.append((name, holding))
                return fn(*args, **kwargs)
            return wrapper

        monkeypatch.setattr(cl, "approvals_lock", recording_lock)
        for name in ("integration_proven", "unapproved_members", "record_positions", "mark_approval_published",
                     "reset_landing" if entry == "landing" else "reset_batch"):
            monkeypatch.setattr(cl, name, observe(name, getattr(cl, name)))

        def publish(_folder, _base, _integration, _expected, *, config):
            if not nested:
                events.append(("publish", holding))
                if path == "publish-refused":
                    raise cl.codeteam_jj.PublishRefused("main", base, "moved")
            return base

        monkeypatch.setattr(cl.codeteam_jj, "publish", publish)
        monkeypatch.setattr(cl.codeteam_jj, "reset_integration", lambda folder, branch, position, *, config: position)
        # reset_onto reads the base's visible commit first; folder here is the team's repo, which has no jj.
        monkeypatch.setattr(cl.codeteam_jj, "current_commit", lambda tree, commit, **kwargs: ("change", commit))
        if entry == "batch":
            publish_landing = cl.publish_landing

            def finish_member(*args, **kwargs):
                nonlocal nested
                nested = True
                try:
                    return publish_landing(*args, **kwargs)
                finally:
                    nested = False

            monkeypatch.setattr(cl, "publish_landing", finish_member)

        def run():
            if entry == "landing":
                cl.publish_landing(team, "change", rec, team.repo, tmp_path)
            else:
                cl.publish_batch(team, rec, team.repo, tmp_path)

        if path == "published":
            run()
        else:
            with pytest.raises(SystemExit) as exc:
                run()
            assert exc.value.code == cl.GATE == 3

        expected = [("integration_proven", None), ("enter", 1), ("unapproved_members", 1)]
        if path != "unapproved":
            expected.append(("publish", 1))
        expected.append(("exit", 1))
        if path == "published":
            expected.extend([("record_positions", None), ("mark_approval_published", None)])
        else:
            expected.extend([("reset_landing" if entry == "landing" else "reset_batch", None),
                             ("record_positions", None)])
        assert events == expected
