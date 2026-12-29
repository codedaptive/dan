from types import SimpleNamespace

import pytest

from dan.landing.cases.real_join_case import real_join_case
from dan.landing.checks.record import record_tool_check
from dan.landing.folders.join import cmd_join


@pytest.mark.parametrize("scenario", [
    "local-edits", "stacked-edits", "stacked-unmatched", "recovery-point", "different-replay", "conflict",
    "pinned-boundary", "unaffected",
])
def test_join_retakes_rewritten_set_partner(tmp_path, monkeypatch, request, capsys, scenario):
    case = real_join_case(tmp_path, monkeypatch, request.addfinalizer, partner=True)
    repo, tree, git = case.repo, case.tree, case.git
    stale = git(repo, "rev-parse", "zone/web")
    tip = git(tree, "rev-parse", "HEAD")
    base = git(tree, "rev-parse", "HEAD^")
    commits = [tip]
    if scenario in ("stacked-edits", "stacked-unmatched"):
        (tree / "app/own.py").write_text("from app.zone import zone\n\ndef own():\n    return zone() + 20\n")
        git(tree, "add", "app/own.py")
        git(tree, "commit", "-m", "second request change")
        tip = git(tree, "rev-parse", "HEAD")
        commits.insert(0, tip)
        record_tool_check(case.ports, case.team, tree, "R", [], 0)
    record = case.team.wo("R")
    record.update(base=base, zone_boundary=case.old, merge_parents=[case.old, stale])
    case.team.save_wo(record)
    originals = {"tip": tip, "base": base, "zone_boundary": case.old,
                 "merge_parents": [case.old, stale], "commits": commits}
    assert base != case.old

    if scenario == "pinned-boundary":
        git(tmp_path / "zwt/app", "commit", "--allow-empty", "-m", "advance zone")
        zone_before = git(repo, "rev-parse", "zone/app")
        assert zone_before != case.old

    if scenario != "unaffected":
        (repo / "web/partner.py").write_text("def partner():\n    return 4\n")
        git(repo, "add", "web/partner.py")
        git(repo, "commit", "-m", "published base")
        (repo / "web/partner.py").write_text("def partner():\n    return 3\n")
        if scenario == "conflict":
            (repo / "app/own.py").write_text("from app.zone import zone\n\ndef own():\n    return zone() + 20\n")
        git(repo, "add", "web/partner.py", "app/own.py")
        git(repo, "commit", "-m", "rewritten partner")
        current = git(repo, "rev-parse", "HEAD")
        git(repo, "update-ref", "refs/heads/zone/web", current, stale)
        assert git(repo, "merge-base", stale, current) == case.old

    releases, proofs, dispatches, observations = [], [], [], []
    real_release = case.ports.history.release_folder
    real_join = case.ports.history.join

    def join(*args, **kwargs):
        dispatches.append((git(tree, "rev-parse", "HEAD"), kwargs.get("with_"),
                           case.ports.history.wuji.status(tree)["partners"], git(repo, "rev-parse", "zone/web")))
        return real_join(*args, **kwargs)

    monkeypatch.setattr(case.ports.history, "join", join)

    def release(folder):
        pin = case.team.wo("R")["retake"]
        assert all(pin[key] == value for key, value in originals.items())
        releases.append(pin)
        result = real_release(folder)
        if scenario == "stacked-unmatched":
            assert git(tree, "show", "HEAD^:app/own.py").endswith("return zone() + 10")
            assert git(tree, "show", "HEAD:app/own.py").endswith("return zone() + 20")
            head = git(tree, "rev-parse", "HEAD")
            squashed = git(tree, "commit-tree", git(tree, "rev-parse", "HEAD^{tree}"),
                           "-p", git(tree, "rev-parse", "HEAD^^"), "-m", "squashed request changes")
            git(tree, "update-ref", "HEAD", squashed, head)
        if scenario == "different-replay":
            (tree / "app/own.py").write_text("from app.zone import zone\n\ndef own():\n    return zone() + 99\n")
            git(tree, "add", "app/own.py")
            git(tree, "commit", "--amend", "--no-edit")
        return result

    monkeypatch.setattr(case.ports.history, "release_folder", release)
    for name in ("unmatched_commits", "patch_present"):
        original = getattr(case.ports.git_history, name)

        def observe(*args, _original=original, _name=name, **kwargs):
            pin = case.team.wo("R").get("retake")
            if pin:
                proofs.append(pin)
            result = _original(*args, **kwargs)
            if scenario == "stacked-unmatched":
                observations.append((_name, args[1:3], result))
            return result

        monkeypatch.setattr(case.ports.git_history, name, observe)

    if scenario in ("different-replay", "conflict"):
        with pytest.raises(SystemExit) as failure:
            cmd_join(case.ports, case.team, SimpleNamespace(wo="R"))
        output = capsys.readouterr()
        assert failure.value.code in (2, 3)
        assert git(repo, "rev-parse", "zone/app") == case.old
        if scenario == "conflict":
            assert "app/own.py" in output.out + output.err
            assert "web/partner.py" not in output.out + output.err
        else:
            assert releases
            assert all(case.team.wo("R")["retake"][key] == value for key, value in originals.items())
            record_tool_check(case.ports, case.team, tree, "R", [], 0)
            with pytest.raises(SystemExit):
                cmd_join(case.ports, case.team, SimpleNamespace(wo="R"))
            assert git(repo, "rev-parse", "zone/app") == case.old
            assert all(case.team.wo("R")["retake"][key] == value for key, value in originals.items())
        return

    if scenario == "pinned-boundary":
        with pytest.raises(SystemExit) as failure:
            cmd_join(case.ports, case.team, SimpleNamespace(wo="R"))
        assert failure.value.code == 3
        assert len(releases) == 1
        assert all(case.team.wo("R")["retake"][key] == value for key, value in originals.items())
        assert case.team.wo("R")["zone_boundary"] == case.old
        assert git(repo, "rev-parse", "zone/app") == zone_before
        record_tool_check(case.ports, case.team, tree, "R", [], 0)

    cmd_join(case.ports, case.team, SimpleNamespace(wo="R"))
    joined = git(repo, "rev-parse", "zone/app")
    own_change = 20 if scenario in ("stacked-edits", "stacked-unmatched") else 10
    assert git(repo, "show", f"{joined}:app/own.py") == f"from app.zone import zone\n\ndef own():\n    return zone() + {own_change}"
    if scenario == "unaffected":
        assert releases == []
        assert dispatches[0][0] == tip
        assert "retake" not in case.team.wo("R")
    else:
        assert releases
        assert dispatches[0][1:] == (("web",), [], current)
        assert git(repo, "show", f"{joined}:web/partner.py") == "def partner():\n    return 1"
        assert git(repo, "merge-base", joined, stale) == case.old
        assert stale not in case.team.wo("R").get("merge_parents", [])
        if scenario == "stacked-unmatched":
            assert any(name == "unmatched_commits" and args == ("HEAD", tip) and set(commits) & set(result)
                       for name, args, result in observations)
            assert any(name == "patch_present" and result is True for name, _, result in observations)
        if scenario == "recovery-point":
            assert proofs
            assert all(all(pin[key] == value for key, value in originals.items()) for pin in proofs)
        if scenario == "pinned-boundary":
            assert len(releases) == 1
            assert proofs
            assert all(pin["zone_boundary"] == case.old for pin in proofs)
            assert git(repo, "merge-base", joined, zone_before) == zone_before
            assert case.team.wo("R")["zone_boundary"] == case.old
