# codechi:test zit
from pathlib import Path

import pytest

from dan.contracts.program.repo import git, isolate
from dan.landing.docs_pass.publication import _put_back, _stage
from dan.landing.landing.prepare import clean_integration_folder
from dan.landing.shared.records import team_type
from dan.program.landing import landing_ports


@pytest.fixture
def literal_repo(tmp_path, monkeypatch):
    isolate(tmp_path, monkeypatch)
    for key, value in {
        "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
    }.items():
        monkeypatch.setenv(key, value)
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    for directory in (":req", "req", "[slug]", "s"):
        (repo / directory).mkdir()
        for name in ("Cargo.lock", "f"):
            (repo / directory / name).write_text("head\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "initial")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\n')
    ports = landing_ports(Path(__file__).resolve().parents[3] / "bin")
    return repo, ports, team_type(ports)(manifest, create=False)


@pytest.mark.parametrize("literal_env", [None, "1"], ids=["env-absent", "env-on"])
@pytest.mark.parametrize("target", [":req/Cargo.lock", "[slug]/Cargo.lock"], ids=["colon", "brackets"])
def test_clean_integration_folder_restores_literal_lockfile(literal_repo, monkeypatch, target, literal_env):
    repo, ports, team = literal_repo
    (repo / target).write_text("staged\n")
    git(repo, "add", ".")
    (repo / target).write_text("edited\n")
    if literal_env is None:
        monkeypatch.delenv("GIT_LITERAL_PATHSPECS", raising=False)
    else:
        monkeypatch.setenv("GIT_LITERAL_PATHSPECS", literal_env)

    clean_integration_folder(ports, team, repo)

    assert (repo / target).read_text() == "head\n"
    assert ports.git_index.status(str(repo)) == {}


@pytest.mark.parametrize("literal_env", [None, "1"], ids=["env-absent", "env-on"])
def test_put_back_restores_literal_paths_only(literal_repo, monkeypatch, literal_env):
    repo, ports, _ = literal_repo
    targets = {":req/f", "[slug]/f"}
    siblings = {"req/f", "s/f"}
    for path in targets | siblings:
        (repo / path).write_text("staged\n")
    git(repo, "add", ".")
    for path in targets | siblings:
        (repo / path).write_text("edited\n")
    if literal_env is None:
        monkeypatch.delenv("GIT_LITERAL_PATHSPECS", raising=False)
    else:
        monkeypatch.setenv("GIT_LITERAL_PATHSPECS", literal_env)

    _put_back(ports, repo, targets)

    for path in sorted(targets):
        assert (repo / path).is_file()
        assert (repo / path).read_text() == "head\n"
    for path in sorted(siblings):
        assert (repo / path).read_text() == "edited\n"
    assert ports.git_index.status(str(repo)) == {"req/f": "MM", "s/f": "MM"}


def test_put_back_removes_only_requested_new_file(literal_repo):
    repo, ports, _ = literal_repo
    (repo / "n").mkdir()
    (repo / "n/new.md").write_text("new\n")
    (repo / "n/keep.md").write_text("keep\n")
    git(repo, "add", ".")

    _put_back(ports, repo, {"n/new.md"})

    assert not (repo / "n/new.md").exists()
    assert (repo / "n/keep.md").read_text() == "keep\n"
    assert ports.git_index.status(str(repo)) == {"n/keep.md": "A "}


@pytest.mark.parametrize(
    "target,sibling,expected",
    [
        pytest.param(":req/f", "req/f", {":req/f": "M ", "req/f": " M"}, id="colon"),
        pytest.param("[slug]/f", "s/f", {"[slug]/f": "M ", "s/f": " M"}, id="brackets"),
    ],
)
def test_stage_stages_literal_paths_only(literal_repo, monkeypatch, target, sibling, expected):
    repo, ports, _ = literal_repo
    for path in (target, sibling):
        (repo / path).write_text("edited\n")
    monkeypatch.delenv("GIT_LITERAL_PATHSPECS", raising=False)

    _stage(ports, repo, {target})

    assert ports.git_index.status(str(repo)) == expected
