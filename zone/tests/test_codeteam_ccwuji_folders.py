"""The history facade's folder verbs under each history, against a fake runner: add_request_folder for one zone,
widen_folder adding only the paths a ccwuji folder lacks, and remove_folder refusing a name two folders share."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

# configured_environment is autouse: importing it writes the jj config and environment for every test here.
from test_codeteam_jj import configured_environment, fake_lock, jj, load_jj  # noqa: F401


JJ = ["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"']
GIT = "/opt/homebrew/bin/git"
CCWUJI = str(Path.home() / ".local/bin/ccwuji")


@pytest.mark.parametrize("history,zone", [
    pytest.param("jj", "zone/a", id="jj"),
    pytest.param("ccwuji", "zone/a", id="ccwuji-request"),
])
def test_add_request_folder(jj, tmp_path, monkeypatch, history, zone):
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'[land]\nhistory = "{history}"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    (tmp_path / ".jj").mkdir()
    folder, zone_folder = tmp_path / "folder", tmp_path / "zone-folder"
    events = []

    def run(argv, **kw):
        events.append((list(argv), str(kw["cwd"])))
        output = '{"verb":"version","ok":true,"version":"0.9.0"}' if argv[0] == CCWUJI and "--version" in argv else (
            '{"verb":"folder","ok":true,"outcome":"made"}' if argv[0] == CCWUJI else "jj 0.47.1\n")
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    jj.add_request_folder(tmp_path, zone_folder, folder, "name", zone, ["src", "lib"],
                          config=tmp_path / "settings.toml", run=run, lock=fake_lock([]))
    if history == "ccwuji":
        assert events == [([CCWUJI, "--version", "--json"], str(tmp_path)),
                          ([CCWUJI, "folder", "request", "a", "name", str(folder), "--paths", "src", "lib",
                            "--json", "--actor", "codeteam-land"], str(tmp_path))]
    else:
        revisions = ["-r", "zone/a"]
        assert events == [(JJ + ["--version"], str(tmp_path)),
                          (JJ + ["workspace", "add", str(folder), "--name", "name", *revisions,
                                 "--sparse-patterns", "empty"], str(zone_folder)),
                          (JJ + ["sparse", "set", "--add", "src", "--add", "lib"], str(folder))]


@pytest.mark.parametrize("has_jj,sparse,listing,paths,added", [
    pytest.param(True, True, "src\n", ["src", "lib"], ("lib",), id="ccwuji-jj-entry-ignored"),
    pytest.param(False, True, "src/\n", ["src", "lib", "docs"], ("lib", "docs"), id="ccwuji-missing-in-order"),
    pytest.param(False, True, "src/\nlib\n", ["src", "lib"], (), id="ccwuji-nothing-missing"),
    pytest.param(False, False, "", ["src", "lib"], (), id="ccwuji-whole-tree"),
])
def test_widen_folder(jj, tmp_path, monkeypatch, has_jj, sparse, listing, paths, added):
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    if has_jj:
        (tmp_path / ".jj").mkdir()
    events = []

    def run(argv, **kw):
        events.append((list(argv), str(kw["cwd"])))
        if argv[1:] == ["config", "--get", "core.sparseCheckout"]:
            return SimpleNamespace(returncode=0 if sparse else 1, stdout="true\n" if sparse else "", stderr="")
        output = listing if "list" in argv else "req/a/name\n" if "--show-current" in argv else (
            json.dumps({"verb": "need", "ok": True, "outcome": "added"}) if argv[0] == CCWUJI else "jj 0.47.1\n")
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    assert jj.widen_folder(tmp_path, paths, config=tmp_path / "settings.toml", run=run) == added
    assert events == [([GIT, "branch", "--show-current"], str(tmp_path)),
                      ([GIT, "config", "--get", "core.sparseCheckout"], str(tmp_path)),
                      *([([GIT, "sparse-checkout", "list"], str(tmp_path))] if sparse else []),
                      *[([CCWUJI, "need", path, "--json"], str(tmp_path)) for path in added]]


@pytest.mark.parametrize("history,found", [
    pytest.param("jj", 0, id="jj"),
    pytest.param("ccwuji", 1, id="ccwuji-request"),
    pytest.param("ccwuji", 2, id="ccwuji-two-zones"),
])
def test_remove_folder(jj, tmp_path, monkeypatch, history, found):
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'[land]\nhistory = "{history}"\n')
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
                                                 if argv[0] == CCWUJI else "jj 0.47.1\n")
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    git = [([GIT, "worktree", "list", "--porcelain"], str(tmp_path))] if history == "ccwuji" else []
    if found == 2:
        with pytest.raises(jj.JjError) as caught:
            jj.remove_folder(tmp_path, "name", config=tmp_path / "settings.toml", run=run)
        assert str(folder) in str(caught.value) and str(tmp_path / "other") in str(caught.value)
        assert events == git
        return
    jj.remove_folder(tmp_path, "name", config=tmp_path / "settings.toml", run=run)
    expected = [([CCWUJI, "folder", "remove", str(folder), "--json", "--actor", "codeteam-land"], str(tmp_path))] if found else [
        (JJ + ["--version"], str(tmp_path)), (JJ + ["workspace", "remove", "name"], str(tmp_path))]
    assert events == git + expected
