# codechi:test zit
"""Partner advice follows the zone's unpublished work, even after Wuji retires a request."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.fakes.team import RequestTeam
from dan.landing.folders.membership import warn_missing_partners
from dan.landing.wo_trees import cut
from dan.testing.landing_folders import folder_case


@pytest.fixture
def zone():
    ports = folder_case()
    team = RequestTeam(ports)
    ports.promotion_store = team.root / "ccwko/store"
    ports.feature_policy = SimpleNamespace(cut=Mock())
    team.m["land"] = {"enabled": True}
    team.zones = {"CorpusKit": [], "ModelRuntimeKit": [], "Storage": []}
    history = ports.git_history
    history.init(str(team.repo))
    history.commit(team.repo, "published\n\nWuji-Request: rwt-old", allow_empty=True)
    history.create_branch(team.repo, "zone/CorpusKit", "main")
    history.checkout(team.repo, "zone/CorpusKit")
    team.save_wo(dict(wo="old", zone="CorpusKit", joined="then", partners=["Storage"]))
    return team, ports


@pytest.mark.parametrize("state", ["live", "retired", "recut"])
def test_missing_partner_warns_once_via_newest_reachable_request(zone, state, capsys):
    team, ports = zone
    history = ports.git_history
    record = dict(wo="pair", zone="CorpusKit", joined="now", partners=["ModelRuntimeKit/first", "Storage"])
    if state == "live":
        team.save_wo(record)
    else:
        team.save_record(team.wo_file("pair").with_suffix(".retired.json"), record)
        if state == "recut":
            team.save_wo(dict(wo="pair", zone="CorpusKit", partners=["Other"]))
    history.commit(team.repo, "first\n\nWuji-Request: rwt-pair", allow_empty=True)
    commit = history.commit(team.repo, "second\n\nWuji-Request: rwt-pair\nWuji-Zone: CorpusKit", allow_empty=True)
    history.commit(team.repo, "unrelated", allow_empty=True)
    warn_missing_partners(ports, team, "CorpusKit", ["Storage/now"])
    assert capsys.readouterr() == ("", f"zone/CorpusKit's head needs ModelRuntimeKit's commits "
                                      f"(via {commit[:12]}); cut with --with ModelRuntimeKit\n")


@pytest.mark.parametrize("named", ["ModelRuntimeKit", "ModelRuntimeKit/request"])
def test_named_unjoined_foreign_or_published_partners_are_silent(zone, named, capsys):
    team, ports = zone
    team.save_wo(dict(wo="pair", zone="CorpusKit", joined="now", partners=["ModelRuntimeKit/work"]))
    team.save_wo(dict(wo="wrong", zone="Other", joined="now", partners=["Storage"]))
    team.save_wo(dict(wo="pending", zone="CorpusKit", partners=["Storage"]))
    ports.git_history.commit(team.repo, "Request: pair, Request: pending. Request: wrong", allow_empty=True)
    warn_missing_partners(ports, team, "CorpusKit", [named])
    assert capsys.readouterr() == ("", "")


def test_warning_precedes_cut_and_preserves_stdout(zone, monkeypatch, capsys):
    team, ports = zone
    team.save_wo(dict(wo="pair", zone="CorpusKit", joined="now", partners=["Storage"]))
    commit = ports.git_history.commit(team.repo, "Request: pair", allow_empty=True)
    target = team.root / "wo/CorpusKit/fresh"

    def create(ports, team, zone, wo, paths, partners, goal, done):
        assert partners is None
        assert capsys.readouterr() == ("", f"zone/CorpusKit's head needs Storage's commits "
                                          f"(via {commit[:12]}); cut with --with Storage\n")
        return target

    monkeypatch.setattr(cut, "wo_cut_folder", create)
    cut.cmd_wo_cut(ports, team, SimpleNamespace(zone="CorpusKit", wo="fresh", goal="g", done="d"))
    assert capsys.readouterr() == (f"{target}\n", "")


def test_merged_request_warns_but_torn_record_does_not_block_cut(zone, capsys):
    team, ports = zone
    history = ports.git_history
    team.save_wo(dict(wo="pair", zone="CorpusKit", joined="now", partners=["Storage"]))
    ports.files.write_text(team.wo_file("torn"), "{")
    tree = history.write_tree(team.repo)
    side = history.commit_tree(team.repo, tree, ("main",), "save\n\nWuji-Request: rwt-pair")
    head = history.commit(team.repo, "Request: torn", allow_empty=True)
    merge = history.commit_tree(team.repo, tree, (head, side), "joined")
    history.update_ref(team.repo, "refs/heads/zone/CorpusKit", merge)
    warn_missing_partners(ports, team, "CorpusKit", [])
    assert capsys.readouterr().err == (f"zone/CorpusKit's head needs Storage's commits "
                                      f"(via {side[:12]}); cut with --with Storage\n")
