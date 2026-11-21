"""Unit contracts for resolving a change to its sole visible commit."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


ROOT = Path(__file__).resolve().parents[2]
CHANGE = "ytqvnlltkqmxrxyzwyknqvltkmxryzqw"
COMMIT = "a" * 40
OLD = "b" * 40
OTHER = "c" * 40


class JjError(Exception):
    pass


class Divergent(JjError):
    def __init__(self, change, commits, retry="squash"):
        self.change_id = change
        self.commits = tuple(commits)
        self.retry = retry
        super().__init__(f"{change}: {', '.join(commits)}; {retry}")


@pytest.fixture
def unit(tmp_path):
    path = ROOT / "share/codeteam_jj_current_commit.py"
    spec = importlib.util.spec_from_file_location("current_commit_unit", path)
    module = importlib.util.module_from_spec(spec)
    module.host = SimpleNamespace(_jj_dir=Mock(), require_version=Mock(), _log=Mock(), _jj=Mock(),
                                  JjError=JjError, Divergent=Divergent, _LIST_COMMITS='commit_id ++ "\\n"')
    spec.loader.exec_module(module)
    return SimpleNamespace(module=module, host=module.host, repo=tmp_path / "repo", config=object(), run=object())


def resolve(unit, revision, **kwargs):
    return unit.module.current_commit(unit.repo, revision, config=unit.config, run=unit.run, **kwargs)


@pytest.mark.parametrize("revision", ["", "zone/cli", "ytq/0", "@-"])
def test_rejects_non_ids_without_jj(unit, revision):
    with pytest.raises(ValueError):
        resolve(unit, revision)
    unit.host._jj_dir.assert_not_called()
    unit.host.require_version.assert_not_called()
    unit.host._log.assert_not_called()
    unit.host._jj.assert_not_called()


def test_missing_repo_is_refused(unit):
    unit.host._jj_dir.side_effect = JjError("no jj repository")
    with pytest.raises(JjError, match="no jj repository"):
        resolve(unit, CHANGE)
    unit.host._jj_dir.assert_called_once_with(unit.repo)
    unit.host._log.assert_not_called()


@pytest.mark.parametrize("revision,outputs,queries,hidden", [
    pytest.param("ytqvnllt", [f"{CHANGE} {COMMIT}\n"], ["change_id(ytqvnllt)"], False,
                 id="change-prefix"),
    pytest.param(OLD[:8], [CHANGE + "\n", f"{CHANGE} {COMMIT}\n"],
                 [OLD[:8], f"change_id({CHANGE})"], True, id="hidden-commit"),
])
def test_current_commit_resolves_visible_change(unit, revision, outputs, queries, hidden):
    unit.host._log.side_effect = outputs
    assert resolve(unit, revision) == (CHANGE, COMMIT)
    assert [call.args[1] for call in unit.host._log.call_args_list] == queries
    if hidden:
        assert "change_id" in unit.host._log.call_args_list[0].args[2]
    else:
        unit.host._jj_dir.assert_called_once_with(unit.repo)
        unit.host.require_version.assert_called_once_with(unit.repo, config=unit.config, run=unit.run)


def test_no_visible_commit_reports_change(unit):
    unit.host._log.return_value = ""
    with pytest.raises(JjError) as caught:
        resolve(unit, CHANGE)
    assert CHANGE in str(caught.value)


@pytest.mark.parametrize("retry", ["fix-folder", "another-command"])
def test_divergence_reports_both_commits_and_retry(unit, retry):
    unit.host._log.return_value = f"{CHANGE} {COMMIT}\n{CHANGE} {OTHER}\n"
    with pytest.raises(Divergent) as caught:
        resolve(unit, CHANGE, retry=retry)
    assert caught.value.change_id == CHANGE
    assert caught.value.commits == (COMMIT, OTHER)
    assert caught.value.retry == retry
    assert all(part in str(caught.value) for part in (CHANGE, COMMIT, OTHER, retry))
