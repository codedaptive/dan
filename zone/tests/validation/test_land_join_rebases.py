# codechi:test zit
import json
from types import SimpleNamespace

import pytest
from dan.landing.cases.real_join_case import real_join_case
from dan.landing.folders import join as joining
from dan.landing.folders import join_save
from dan.testing.landing_jobs import isolate


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, joining, 'git')
    isolate(monkeypatch, join_save, 'now')


def _zone_tip(repo, git, old, scenario):
    tip = old
    if scenario != "on-tip":
        changed = "app/own.py" if scenario == "old-base-conflict" else (
            "app/zone.py" if scenario in ("old-base", "docs-between-tries", "intersecting-between-tries",
                                          "jin0-intersecting-moved") else "README.md")
        content = {"app/own.py": "from app.zone import zone\n\ndef own():\n    return zone() + 20\n",
                   "app/zone.py": "def zone():\n    return 2\n"}.get(changed, "zone change\n")
        (repo / changed).write_text(content)
        git(repo, "add", changed)
        git(repo, "commit", "-m", "zone change")
        tip = git(repo, "rev-parse", "HEAD")
        git(repo, "update-ref", "refs/heads/zone/app", tip, old)
    return tip


@pytest.mark.parametrize("scenario", ["on-tip", "old-base", "old-base-conflict",
                                      "docs-between-tries", "intersecting-between-tries",
                                      "jin0-docs-moved", "jin0-intersecting-moved",
                                      "jin0-set-partner-docs-moved", "jin0-no-index"])
def test_join_rebases_before_proof_and_carries_own_diff(tmp_path, monkeypatch, request, scenario):
    jin = 0 if scenario.startswith("jin0-") else 2
    with_partner = scenario == "jin0-set-partner-docs-moved"
    case = real_join_case(tmp_path, monkeypatch, request.addfinalizer, jin=jin, partner=with_partner,
                          indexed=jin == 0 and scenario != "jin0-no-index")
    repo, git, ports, team = case.repo, case.git, case.ports, case.team
    old, checks, original = case.old, case.checks, case.original
    tip = _zone_tip(repo, git, old, scenario)

    second_tip = []
    if scenario in ("docs-between-tries", "intersecting-between-tries"):
        prove = ports.jin.prove

        def prove_with_move(*args, **kwargs):
            answer = prove(*args, **kwargs)
            if not second_tip:
                changed = "README.md" if scenario == "docs-between-tries" else "app/zone.py"
                (repo / changed).write_text("second zone change\n" if changed == "README.md"
                                            else "def zone():\n    return 3\n")
                git(repo, "add", changed)
                git(repo, "commit", "-m", "second zone change")
                second_tip.append(git(repo, "rev-parse", "HEAD"))
                git(repo, "update-ref", "refs/heads/zone/app", second_tip[0], tip)
            return answer

        ports.jin.prove = prove_with_move

    exit_code = None
    try:
        joining.cmd_join(ports, team, SimpleNamespace(wo="R"))
    except SystemExit as error:
        exit_code = error.code

    if scenario in ("jin0-intersecting-moved", "jin0-no-index"):
        assert exit_code == 3
        assert git(repo, "rev-parse", "zone/app") == tip
        assert not ports.jin.calls
        assert [json.loads(line) for line in checks.read_text().splitlines()] == [original]
        return
    assert exit_code == (2 if scenario == "old-base-conflict" else None)
    if with_partner:
        joined = git(repo, "rev-parse", "zone/app")
        assert git(repo, "show", joined + ":app/own.py") == "from app.zone import zone\n\ndef own():\n    return zone() + 10"
        assert not ports.jin.calls
        return
    saved = team.wo("R")
    if scenario in ("docs-between-tries", "intersecting-between-tries"):
        assert len(second_tip) == 1
        assert saved["rebases"] == 2
    else:
        assert saved["zone_boundary"] == (old if scenario == "old-base-conflict" else tip)
        assert saved.get("rebases", 0) == (0 if scenario == "on-tip" else 1)
    joined = git(repo, "rev-parse", "zone/app")
    if scenario == "old-base-conflict":
        assert joined == tip
        assert not ports.jin.calls
        return
    assert git(repo, "rev-parse", joined + "^") == (second_tip[0] if second_tip else tip)
    assert git(repo, "show", joined + ":app/own.py") == "from app.zone import zone\n\ndef own():\n    return zone() + 10"
    assert [call[3] for call in ports.jin.calls] == ([] if jin == 0 else [tip, *second_tip])
    rows = [json.loads(line) for line in checks.read_text().splitlines()]
    if scenario in ("old-base", "jin0-docs-moved"):
        assert len(rows) == 2
        assert rows[1]["own_diff"] == original["own_diff"]
        assert rows[1]["carried_from"] == original["tree"]
        assert rows[1]["tree"] == git(repo, "rev-parse", joined + "^{tree}")
    assert not list((team.dir / "findings").glob("*.json*"))
