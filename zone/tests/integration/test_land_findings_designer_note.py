# codechi:test zit
import json
import shlex
from pathlib import Path
from unittest.mock import Mock

import pytest

from dan.landing.cases.attribute_commands import attribute_commands
from dan.landing.cases.pinned_ccwko import pinned_ccwko
from dan.landing.cases.real_join_case import real_join_case


def test_publish_files_fix_forwards_and_notifies_designer(tmp_path, monkeypatch, request):
    setup = real_join_case(tmp_path, monkeypatch, request.addfinalizer, feature=True, native_receipts=True)
    pinned_ccwko(tmp_path / "home")
    Path(setup.ports.promotion_store).mkdir(parents=True, exist_ok=True)
    attribute_commands(setup, monkeypatch)
    setup.manifest.write_text(setup.manifest.read_text() +
                              '\n[[assistants]]\nname = "Designer"\nrole = "designer"\ntier = "design"\n')
    command, git, repo = setup.command, setup.git, setup.repo
    command("wo-cut", "app", "a", "--goal", "goal", "--done", "done")
    setup.change("app", "a")
    command("join", "a")
    command("zit", "app")
    command("squash", "app", "-m", "change\n\nFIX-FORWARD: app/a.py:1 sev 2: first evidence\n"
            "FIX-FORWARD: web/base.txt:1 sev 2: second evidence\n"
            "FIX-FORWARD: app/a.py:1 sev 2: first evidence")
    change = setup.ports.history.squash_out(repo, repo, "main", "zone/app")
    change, commit = setup.ports.history.resolve_revision(repo, change)
    command("approve", change, commit)
    command("land-change", change)
    with pytest.raises(SystemExit) as combined:
        command("combined-tests-run")
    assert combined.value.code == 0
    spawn = Mock(return_value=1)
    monkeypatch.setattr(setup.ports.proc, "spawn_detached", spawn)
    command("land-verdict", change, "pass")
    assert git(repo, "rev-parse", "main") != setup.old
    rows = json.loads((setup.team.dir / "findings" / f"{change}.json").read_text())
    assert [(row["id"], row["zone"], row["where"], row["what"]) for row in rows] == [
        (f"{change}#1", "app", "app/a.py:1", "first evidence"),
        (f"{change}#2", "web", "web/base.txt:1", "second evidence"),
    ]
    deliveries = [shlex.split(call.args[0][2]) for call in spawn.call_args_list]
    notes = [words for words in deliveries if len(words) >= 3 and words[-3:-1] == ["NOTE", "Designer"]]
    assert len(notes) == 2
    for row in rows:
        matching = [words[-1] for words in notes if words[-1].startswith(f'FINDING {row["id"]} |')]
        assert len(matching) == 1
        assert f' | zone {row["zone"]} | ' in matching[0]
        assert all(token in matching[0] for token in (row["where"], row["what"], row["kind"]))
    assert not [words for words in deliveries if len(words) >= 3 and words[-3] == "REQUEST"]
