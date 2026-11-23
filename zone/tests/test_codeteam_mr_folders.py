import json
from types import SimpleNamespace

import pytest

# configured_environment is autouse: importing it writes the jj config and environment for every test here.
from test_codeteam_jj import configured_environment, fake_lock, jj  # noqa: F401


JJ = ["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"']
GIT = "/opt/homebrew/bin/git"
MR = "/Users/bob/.local/bin/mr"


@pytest.mark.parametrize("history,zone", [
    pytest.param("jj", "zone/a", id="jj"),
    pytest.param(None, "zone/a", id="absent"),
    pytest.param("mr", "zone/a", id="mr-request"),
    pytest.param("mr", ["zone/a", "zone/b"], id="mr-set-member"),
])
def test_add_request_folder(jj, tmp_path, monkeypatch, history, zone):
    manifest = tmp_path / "team.toml"
    manifest.write_text("[land]\n" + (f'history = "{history}"\n' if history else ""))
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    (tmp_path / ".jj").mkdir()
    folder, zone_folder = tmp_path / "folder", tmp_path / "zone-folder"
    events = []

    def run(argv, **kw):
        events.append((list(argv), str(kw["cwd"])))
        output = '{"verb":"version","ok":true,"version":"0.3.0"}' if argv[0] == MR and "--version" in argv else (
            '{"verb":"folder","ok":true,"outcome":"made"}' if argv[0] == MR else "jj 0.47.1\n")
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    jj.add_request_folder(tmp_path, zone_folder, folder, "name", zone, ["src", "lib"],
                          config=tmp_path / "settings.toml", run=run, lock=fake_lock([]))
    if history == "mr" and isinstance(zone, str):
        assert events == [([MR, "--version", "--json"], str(tmp_path)),
                          ([MR, "folder", "request", "a", "name", str(folder), "--paths", "src", "lib",
                            "--json", "--actor", "codeteam-land"], str(tmp_path))]
    else:
        revisions = ["-r", "zone/a", "-r", "zone/b"] if isinstance(zone, list) else ["-r", "zone/a"]
        assert events == [(JJ + ["--version"], str(tmp_path)),
                          (JJ + ["workspace", "add", str(folder), "--name", "name", *revisions,
                                 "--sparse-patterns", "empty"], str(zone_folder)),
                          (JJ + ["sparse", "set", "--add", "src", "--add", "lib"], str(folder))]


REQ_HEAD = "refs/heads/req/a/name"


@pytest.mark.parametrize("history,has_jj,head,listing,paths,added", [
    pytest.param("jj", False, None, "src\n", ["src", "lib"], ("lib",), id="jj"),
    pytest.param(None, False, None, "src\n", ["src", "lib"], ("lib",), id="absent"),
    pytest.param("mr", True, None, "src\n", ["src", "lib"], ("lib",), id="mr-jj-zone"),
    pytest.param("mr", False, REQ_HEAD, "src/\n", ["src", "lib", "docs"], ("lib", "docs"), id="mr-missing-in-order"),
    pytest.param("mr", False, REQ_HEAD, "src/\nlib\n", ["src", "lib"], (), id="mr-nothing-missing"),
    pytest.param("mr", False, "refs/heads/zone/a", "src\n", ["src", "lib"], None, id="mr-zone-folder-g1"),
    pytest.param("mr", False, "refs/heads/zone/a", "src\nlib\n", ["src", "lib"], (), id="mr-zone-folder-none-missing"),
])
def test_widen_folder(jj, tmp_path, monkeypatch, history, has_jj, head, listing, paths, added):
    manifest = tmp_path / "team.toml"
    manifest.write_text("[land]\n" + (f'history = "{history}"\n' if history else ""))
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    if has_jj:
        (tmp_path / ".jj").mkdir()
    events = []

    def run(argv, **kw):
        events.append((list(argv), str(kw["cwd"])))
        output = head + "\n" if "symbolic-ref" in argv else listing if "list" in argv else (
            json.dumps({"verb": "need", "ok": True, "outcome": "added"}) if argv[0] == MR else "jj 0.47.1\n")
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    if added is None:
        with pytest.raises(jj.JjError, match="G1"):
            jj.widen_folder(tmp_path, paths, config=tmp_path / "settings.toml", run=run)
        assert events == [([GIT, "sparse-checkout", "list"], str(tmp_path)),
                          ([GIT, "symbolic-ref", "HEAD"], str(tmp_path))]
        return
    assert jj.widen_folder(tmp_path, paths, config=tmp_path / "settings.toml", run=run) == added
    if history == "mr" and not has_jj:
        # HEAD is read only when a path is missing: nothing missing means no read beyond the listing.
        head_read = [([GIT, "symbolic-ref", "HEAD"], str(tmp_path))] if added else []
        assert events == [([GIT, "sparse-checkout", "list"], str(tmp_path)), *head_read,
                          *[([MR, "need", path, "--json"], str(tmp_path)) for path in added]]
    else:
        assert events == [(JJ + ["--version"], str(tmp_path)),
                          (JJ + ["--ignore-working-copy", "sparse", "list"], str(tmp_path)),
                          (JJ + ["sparse", "set", "--add", "lib"], str(tmp_path))]


@pytest.mark.parametrize("history,found", [
    pytest.param("jj", 0, id="jj"), pytest.param(None, 0, id="absent"),
    pytest.param("mr", 1, id="mr-request"), pytest.param("mr", 0, id="mr-jj-fallback"),
    pytest.param("mr", 2, id="mr-two-zones"),
])
def test_remove_folder(jj, tmp_path, monkeypatch, history, found):
    manifest = tmp_path / "team.toml"
    manifest.write_text("[land]\n" + (f'history = "{history}"\n' if history else ""))
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    folder = tmp_path / "request"
    listing = f"worktree {tmp_path}\nHEAD 123\nbranch refs/heads/main\n\n"
    if found:
        listing += f"worktree {folder}\nHEAD 456\nbranch refs/heads/req/a/name\n\n"
    if found == 2:
        listing += f"worktree {tmp_path / 'other'}\nHEAD 789\nbranch refs/heads/req/b/name\n\n"
    events = []

    def run(argv, **kw):
        events.append((list(argv), str(kw["cwd"])))
        output = listing if argv[0] == GIT else (json.dumps({"verb": "folder", "ok": True, "outcome": "removed"})
                                                 if argv[0] == MR else "jj 0.47.1\n")
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    git = [([GIT, "worktree", "list", "--porcelain"], str(tmp_path))] if history == "mr" else []
    if found == 2:
        with pytest.raises(jj.JjError) as caught:
            jj.remove_folder(tmp_path, "name", config=tmp_path / "settings.toml", run=run)
        assert str(folder) in str(caught.value) and str(tmp_path / "other") in str(caught.value)
        assert events == git
        return
    jj.remove_folder(tmp_path, "name", config=tmp_path / "settings.toml", run=run)
    expected = [([MR, "folder", "remove", str(folder), "--json", "--actor", "codeteam-land"], str(tmp_path))] if found else [
        (JJ + ["--version"], str(tmp_path)), (JJ + ["workspace", "remove", "name"], str(tmp_path))]
    assert events == git + expected
