# codechi:test zit
import json
import os
import subprocess
from unittest.mock import Mock

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.git import GitAdapter
from dan.adapters.proc import ProcAdapter
from dan.fakes.team import RequestTeam
from dan.landing.land_files import LANDING_FILE
from dan.landing.publication import batch, single
from dan.landing.publication.heads_publish import publish_heads
from dan.paths.landing import PUBLISHED_FILE
from dan.testing.landing_folders import folder_case


@pytest.mark.parametrize("case", ["pushed", "failed"])
def test_publish_heads_real_git(tmp_path, case):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="Test", GIT_COMMITTER_NAME="Test",
               GIT_AUTHOR_EMAIL="test@example.invalid", GIT_COMMITTER_EMAIL="test@example.invalid")
    repo, remote = tmp_path / "repo", tmp_path / "remote.git"
    repo.mkdir()
    for folder, args in ((repo, ("init", "-b", "develop-2.x")),
                         (tmp_path, ("init", "--bare", str(remote)))):
        subprocess.run(["git", "-C", str(folder), *args], env=env, check=True, capture_output=True)
    for message in ("base", "landed"):
        subprocess.run(["git", "-C", str(repo), "commit", "--allow-empty", "-m", message],
                       env=env, check=True, capture_output=True)
    git = GitAdapter(ProcAdapter(), LocalFiles(), env=env)
    base = git.resolve(str(repo), "HEAD^")
    tip = git.resolve(str(repo), "HEAD")
    ref = "refs/heads/develop-2.x"
    if case == "failed":
        git.push_ref(str(repo), str(remote), ref, tip)
    ports = folder_case()
    ports.files = LocalFiles()
    ports.git_history = git
    team = RequestTeam(ports, root=tmp_path)
    team.m.update(base="develop-2.x", heads_remote=str(remote))
    commit = tip if case == "pushed" else base
    assert publish_heads(ports, team, commit) == (0 if case == "pushed" else 7)
    refs = git.remote_refs(str(repo), str(remote), ("refs/heads/*",))
    assert refs == {ref: tip}
    rows = [json.loads(line) for line in (team.dir / "landed.log").read_text().splitlines()]
    assert len(rows) == 1
    assert rows[0]["heads_push"] == case
    assert rows[0]["remote"] == str(remote)
    assert rows[0]["ref"] == ref
    assert rows[0]["commit"] == commit
    assert rows[0]["read_back"] == tip
    if case == "failed":
        assert rows[0]["error"]


@pytest.mark.parametrize("path,refused", [("single", False), ("single", True), ("member", False),
                                          ("batch", False), ("batch", True)])
def test_publication_pushes_heads(monkeypatch, path, refused):
    ports = folder_case()
    team = RequestTeam(ports)
    git, repo, remote = ports.git_history, str(team.repo), "/remote"
    ref = "refs/heads/develop-2.x"
    git.init(repo)
    git.init(remote)
    base = git.commit(repo, "base", allow_empty=True)
    tip = git.commit(repo, "landed", allow_empty=True)
    other = git.commit_tree(repo, git.write_tree(repo), (base,), "other")
    team.m.update(base="develop-2.x", heads_remote=remote)
    if refused:
        git.push_ref(repo, remote, ref, other)
    for module, names in (
            (single, "record_positions move_live_checkout queue_docs_job _end_published_set file_held_findings "
                     "file_squash_fix_forwards notify_dependents ask_review"),
            (batch, "record_positions move_live_checkout"), (single.publication_journal, "pack_refs"),
            (single.checks_owed, "off_path_fix_forward file_placeless"), (batch.moves_records, "mark_published_moves"),
            (single.approval_storage, "mark_approval_published"),
            (single.publication_followups, "close_published_fixes queue_zone_moves")):
        for name in names.split():
            monkeypatch.setattr(module, name, Mock())
    monkeypatch.setattr(single.publication_rows, "published_row",
                        lambda ports, rec, target, folder: {"change_id": rec["change_id"], "commit": target})
    members = [dict(zone=zone, commit=zone, change_id=zone.upper()) for zone in ("app", "web")]
    shared = dict(base=base, time="now")
    rec = {"batch": members, **shared} if path == "batch" else {**members[0], **shared}
    team.save_record(team.dir / LANDING_FILE, rec)
    try:
        if path == "batch":
            batch.publish_batch(ports, team, rec, team.repo, published=tip)
        else:
            single.publish_landing(ports, team, "APP", rec, team.repo, published=tip, heads=path == "single")
    except SystemExit as stopped:
        assert refused and stopped.code == 7
    else:
        assert not refused
    assert git.refs(remote) == ({} if path == "member" else {ref: other if refused else tip})
    published = ports.files.read_text(team.dir / PUBLISHED_FILE).splitlines()
    assert [json.loads(row)["change_id"] for row in published] == (["APP", "WEB"] if path == "batch" else ["APP"])
    log = team.dir / "landed.log"
    pushes = [json.loads(row)["heads_push"] for row in ports.files.read_text(log).splitlines()
              ] if ports.files.exists(log) else []
    assert pushes == ([] if path == "member" else ["failed" if refused else "pushed"])
