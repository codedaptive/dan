"""Unit contracts for cutting a fix workspace at a visible change."""
import importlib.util
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("fix_folder_unit_jj", ROOT / "share/codeteam_jj.py")
jj = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(jj)
CHANGE = "ytqvnlltkqmxrxyzwyknqvltkmxryzqw"
CURRENT = "a" * 40
OLD = "b" * 40
OTHER = "c" * 40


@pytest.fixture
def unit(tmp_path):
    repo = tmp_path / "repo"
    (repo / ".jj").mkdir(parents=True)
    config = tmp_path / "jj.toml"
    config.write_text("")
    state = SimpleNamespace(repo=repo, parent=tmp_path / "guard", config=config,
                            calls=[], visible=[CURRENT], locked=False, locks=[])

    def run(argv, **kwargs):
        state.calls.append((argv, kwargs["cwd"], state.locked))
        if "--version" in argv:
            out = "jj 0.47.1\n"
        elif "workspace" in argv and "add" in argv:
            out = ""
        elif "log" in argv:
            revision = argv[argv.index("-r") + 1]
            if revision == OLD[:8] or revision == OLD:
                out = CHANGE + "\n"
            elif revision == "@-":
                out = CURRENT + "\n"
            elif revision.startswith("change_id("):
                template = argv[argv.index("-T") + 1]
                if "change_id" in template and "commit_id" not in template:
                    out = "".join(CHANGE + "\n" for _ in state.visible)
                elif "change_id" in template:
                    out = "".join(f"{CHANGE} {commit}\n" for commit in state.visible)
                else:
                    out = "".join(commit + "\n" for commit in state.visible)
            else:
                raise AssertionError(f"unexpected revision {revision}")
        else:
            raise AssertionError(f"unexpected jj call {argv}")
        return SimpleNamespace(returncode=0, stdout=out, stderr="")

    @contextmanager
    def lock(path):
        state.locks.append(path)
        state.locked = True
        try:
            yield
        finally:
            state.locked = False

    state.run, state.lock = run, lock
    return state


def invoke(unit, revision):
    return jj.fix_folder(unit.repo, unit.parent, revision, config=unit.config, run=unit.run, lock=unit.lock)


def adds(unit):
    return [(argv, cwd, locked) for argv, cwd, locked in unit.calls if "workspace" in argv and "add" in argv]


@pytest.mark.parametrize("revision", ["", "zone/cli", "ytq/0", "@-"])
def test_invalid_revision_makes_no_jj_call(unit, revision):
    with pytest.raises(ValueError):
        invoke(unit, revision)
    assert unit.calls == []


def test_non_jj_repo_is_refused(unit):
    (unit.repo / ".jj").rmdir()
    with pytest.raises(jj.JjError, match="no jj repository"):
        invoke(unit, CHANGE)
    assert not adds(unit)


def test_change_revision_adds_current_workspace_under_lock(unit):
    result = invoke(unit, CHANGE[:8])
    folder = unit.parent / "fix-ytqvnlltkqmx"
    assert result == (CHANGE, CURRENT, folder, "fix-ytqvnlltkqmx")
    assert any("--version" in argv for argv, _, _ in unit.calls)
    assert any("change_id(ytqvnllt)" in argv for argv, _, _ in unit.calls)
    assert unit.locks == [unit.repo / ".jj" / jj.LOCK_NAME]
    [(argv, cwd, locked)] = adds(unit)
    assert cwd == str(unit.repo) and locked
    assert argv[argv.index("add") + 1] == str(folder)
    assert argv[argv.index("--name") + 1] == "fix-ytqvnlltkqmx"
    assert argv[argv.index("-r") + 1] == f"change_id({CHANGE})"
    assert "--sparse-patterns" not in argv
    assert any("@-" in argv and cwd == str(folder) for argv, cwd, _ in unit.calls)


def test_commit_revision_is_resolved_before_adding(unit):
    result = invoke(unit, OLD[:8])
    assert result[0:2] == (CHANGE, CURRENT)
    assert any(OLD[:8] in argv and "log" in argv for argv, _, _ in unit.calls)
    assert any(f"change_id({CHANGE})" in argv and "log" in argv for argv, _, _ in unit.calls)
    [(argv, _, _)] = adds(unit)
    assert argv[argv.index("-r") + 1] == f"change_id({CHANGE})"


def test_no_visible_commit_reports_change_without_add(unit):
    unit.visible = []
    with pytest.raises(jj.JjError) as caught:
        invoke(unit, CHANGE)
    assert CHANGE in str(caught.value)
    assert not adds(unit)


def test_divergence_names_all_commits_without_add(unit):
    unit.visible = [CURRENT, OTHER]
    with pytest.raises(jj.Divergent) as caught:
        invoke(unit, CHANGE)
    assert caught.value.change_id == CHANGE
    assert set(caught.value.commits) == {CURRENT, OTHER}
    assert caught.value.retry == "fix-folder"
    assert all(part in str(caught.value) for part in (CURRENT, OTHER, "fix-folder"))
    assert not adds(unit)


def test_existing_folder_is_refused_without_add(unit):
    folder = unit.parent / "fix-ytqvnlltkqmx"
    folder.mkdir(parents=True)
    with pytest.raises(jj.JjError) as caught:
        invoke(unit, CHANGE)
    assert str(folder) in str(caught.value)
    assert not adds(unit)
