# codechi:test zit
"""The stamp follows the published history and recovers from interruption without double bumps."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.docs_pass import publication, targets
from dan.landing.land_files import STAMPS_FILE
from dan.testing.landing_review import review_case


@pytest.fixture
def case(shared_files):
    team, ports = review_case(shared_files)
    team.v55 = True
    team.cfg["docs"] = {"enabled": True}
    rec = dict(position="0123456789abcdef", base="published", change_id="fresh")
    return team, ports, rec


@pytest.mark.parametrize("current,expected", [("1.0.0", (1, 1, 0)), ("1.5.0", (1, 5, 0))])
def test_minor_bump_keeps_higher_hand_version(case, monkeypatch, current, expected):
    team, ports, _ = case
    path = "a/A_SPEC.md"
    ports.files.ensure_folder(team.repo / "a")
    ports.files.write_text(team.repo / path, f"---\nversion: {current}\n---\n")
    monkeypatch.setattr(targets, "git", Mock(return_value=SimpleNamespace(stdout="---\nversion: 1.0.0\n---\n")))
    assert targets.document_targets(ports, team, team.repo, {path: "minor"}, "base") == {path: expected}


def test_commit_stages_only_stamp_paths_and_records_coverage(case, monkeypatch):
    team, ports, rec = case
    paths = ["a/A_CHANGELOG.md", "a/A_SPEC.md"]
    ports.commit_files = Mock(return_value="stamp")
    monkeypatch.setattr(publication, "out", Mock(return_value="stamp"))
    monkeypatch.setattr(publication, "_changed", Mock(return_value={"existing", *paths}))
    stage = Mock()
    monkeypatch.setattr(publication, "_stage", stage)
    monkeypatch.setattr(publication, "write_publish_stamp", lambda p, t, f, b, rows, ready: ready())
    record = Mock()
    monkeypatch.setattr(publication, "record_positions", record)
    assert publication._commit(ports, team, rec, team.repo, "name", [{}], {"existing"}, ["one", "two"]) == "stamp"
    stage.assert_called_once_with(ports, team.repo, set(paths))
    [commit] = ports.commit_files.call_args_list
    assert commit.args[:2] == (team.repo, paths)
    assert commit.args[2].startswith("docs:") and commit.args[2].endswith("Docs-Stamp-Covers: one two\nMade-By: codeteam-land")
    record.assert_called_once_with(ports, team, {"refs/heads/integration": "stamp"}, "docs-stamp")


@pytest.mark.parametrize("case_name", ["ok", "after-fails", "positions-fail", "journal-fails", "covered-on-base"])
def test_retry_never_stamps_a_committed_change_twice(case, case_name, monkeypatch):
    team, ports, rec = case
    path = team.dir / STAMPS_FILE
    history = {"base": {"old"}, "integration": set()}
    if case_name == "covered-on-base":
        history["base"].update(["one", "two"])
    monkeypatch.setattr(publication, "_stamped_on",
                        lambda p, t, rev: history["integration" if ".." in rev else "base"])
    monkeypatch.setattr(publication, "owed_published", Mock(return_value=[{"change_id": k} for k in ("old", "one", "two")]))
    monkeypatch.setattr(publication, "published_doc_rows", Mock(return_value=[{}]))
    monkeypatch.setattr(publication, "_changed", Mock(side_effect=[{"before"}, {"before", "own"}]))
    restore = Mock()
    monkeypatch.setattr(publication, "_put_back", restore)
    def commit(p, t, record, folder, name, rows, before, covers):
        assert covers == ["one", "two"] and before == {"before"}
        if case_name == "after-fails":
            raise RuntimeError("after step failed")
        history["integration"].update(covers)
        if case_name == "positions-fail":
            raise OSError("positions")
        return "stamp"
    write = Mock(side_effect=commit)
    monkeypatch.setattr(publication, "_commit", write)
    if case_name == "journal-fails":
        monkeypatch.setattr(ports.files, "append", Mock(side_effect=OSError("journal")))
    result = publication.stamp_in_landing(ports, team, rec, team.repo)
    if case_name == "ok":
        assert result == "docs-stamp-0123456789"
        row = json.loads(ports.files.read_text(path))
        assert (row["commit"], row["covers"], row["made_by"]) == ("stamp", ["one", "two"], "codeteam-land")
    else:
        assert result is None and not ports.files.exists(path)
    if case_name == "after-fails":
        restore.assert_called_once_with(ports, team.repo, {"own"})
        assert not history["integration"]
    else:
        assert publication.stamp_in_landing(ports, team, rec, team.repo) is None
    assert write.call_count == int(case_name != "covered-on-base")
