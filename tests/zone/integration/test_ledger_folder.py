# codechi:test zit
"""The open ledger, closed ledger and backlog use the same lane folder."""
import errno
import re

import pytest
from dan.fakes.git import FakeGit
from dan.model.errors import FileError
from dan.paths.env_name import env_name
from dan.zone.cmd_backlog import cmd_backlog
from dan.zone.cmd_ledger import cmd_ledger


@pytest.fixture
def lane(zone_ports, tmp_path, capsys):
    p = zone_ports
    p.env = {}
    p.git = FakeGit(p.clock, files=p.files)
    repo = tmp_path / "repo"
    p.git.init(str(repo))
    p.git.working(str(repo)).files["README"] = b"readme"
    p.git.stage(str(repo))
    p.git.commit(str(repo), "init")
    p.git.add_worktree(str(repo), str(tmp_path / "wt1"), "HEAD", branch="wt1")
    for name in ("repo/sub", "wt1", "zonefolder", "lane/ledger"):
        p.files.ensure_folder(tmp_path / name)

    def command(cwd, *args):
        p.cwd = tmp_path / cwd
        function = cmd_backlog if args == ("backlog",) else cmd_ledger
        assert function([] if function is cmd_backlog else list(args), ports=p) == 0
        output = capsys.readouterr()
        assert not output.err
        return output.out

    return p, command


def closed(files, root, name, tree):
    assert files.exists(root / ".ledger.md")
    assert re.fullmatch(fr"{name} · {tree} · \d{{4}}-\d{{2}}-\d{{2}}T\d{{2}}:\d{{2}}\n",
                        files.read_text(root / ".ledger-closed"))


def test_plain_folder(lane, tmp_path):
    p, call = lane
    folder = tmp_path / "zonefolder"
    call("zonefolder", "add", "r1")
    assert p.files.read_text(folder / ".ledger.md") == "r1 · queued · -\n"
    call("zonefolder", "stage", "r1", "lead", "wtA")
    call("zonefolder", "add", "r2")
    call("zonefolder", "first", "r2")
    assert call("zonefolder") == "r2 · queued · -\nr1 · lead · wtA\n"
    call("zonefolder", "close", "r1")
    closed(p.files, folder, "r1", "wtA")
    assert call("zonefolder", "backlog").startswith("zonefolder: now r2 ")
    assert p.files.list_folder(folder) == [".ledger-closed", ".ledger.md"]
    call("zonefolder", "add", "r3")
    call("zonefolder", "stage", "r3", "lead", "wtX")
    call("zonefolder", "stage", "r3", "review", "-")
    assert "r3 · review · wtX" in p.files.read_text(folder / ".ledger.md").splitlines()


def test_common_excludes(lane, tmp_path):
    p, call = lane
    exclude = tmp_path / "repo/.git/info/exclude"
    def unstaged(folder):
        tree = p.git.working(str(folder))
        for name in p.files.list_folder(folder):
            if name.startswith(".ledger"):
                tree.files[name] = p.files.read_bytes(folder / name)
        p.git.stage(str(folder))
        assert not any(name.startswith(".ledger") for name in tree.index)

    for name in ("w1", "w2"):
        call("wt1", "add", name)
        call("wt1", "close", name)
        for suffix in (".ledger.md", ".ledger-closed"):
            assert p.files.exists(tmp_path / "wt1" / suffix)
            assert p.files.read_text(exclude).splitlines().count("/" + suffix) == 1
        unstaged(tmp_path / "wt1")
    p.files.write_atomic(exclude, "# lead\n# mid\nkeep-me")
    call("wt1", "add", "w3")
    assert p.files.read_text(exclude) == "# lead\n# mid\nkeep-me\n/.ledger.md\n/.ledger-closed\n"
    call("repo/sub", "add", "s1")
    assert p.files.read_text(tmp_path / "repo/.ledger.md") == "s1 · queued · -\n"
    assert not p.files.exists(tmp_path / "repo/sub/.ledger.md")
    call("repo", "add", "m1")
    assert "m1 · queued · -" in p.files.read_text(tmp_path / "repo/.ledger.md").splitlines()
    unstaged(tmp_path / "repo")


def test_named_folder(lane, tmp_path):
    p, call = lane
    call("repo", "add", "s1")
    root = tmp_path / "lane"
    p.env[env_name("CODETEAM_LEDGER_ROOT")] = str(root)
    call("lane/ledger", "add", "L1")
    assert p.files.read_text(root / ".ledger.md") == "L1 · queued · -\n"
    assert not p.files.exists(root / "ledger/.ledger.md")
    assert call("lane/ledger", "backlog").startswith("lane: now L1 ")
    before = p.files.read_bytes(tmp_path / "repo/.ledger.md")
    call("repo/sub", "close", "L1")
    closed(p.files, root, "L1", "-")
    assert p.files.read_bytes(tmp_path / "repo/.ledger.md") == before
    assert not p.files.exists(tmp_path / "repo/.ledger-closed")


def test_linked_ledger(zone_ports, tmp_path):
    from dan.zone.write_ledger import write_ledger

    link = tmp_path / ".ledger.md"
    target = tmp_path / "elsewhere"
    files = zone_ports.files
    files.write_text(target, "old")
    inode = files.info(target).inode
    files.links[link] = target
    write_ledger(tmp_path, [("request", "queued", "-")], ports=zone_ports)
    assert files.is_link(link)
    assert files.info(target).inode == inode
    assert files.read_text(target) == "request · queued · -\n"
    files.ensure_folder(tmp_path / "folder")
    files.links[link] = tmp_path / "folder"
    with pytest.raises(FileError) as caught:
        write_ledger(tmp_path, [], ports=zone_ports)
    assert caught.value.errno == errno.EISDIR
    assert caught.value.filename == str(link)
