# codechi:test zit
from pathlib import Path

import pytest

from dan.contracts.program.repo import git, isolate
from dan.landing.docs_pass.publication import _put_back, _stage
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
