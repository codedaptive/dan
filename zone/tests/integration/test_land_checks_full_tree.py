# codechi:test zit
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from dan.landing.checks.command import tool_check
from dan.model.errors import GitError
from dan.paths.env_prefix import env_prefix
from dan.paths.fault_log import fault_log_path
from dan.program.landing import open_landing


@pytest.mark.parametrize("case,sparse,check_exit,expected", [
    pytest.param("missing-crate", ("/docs/",), 0, 0, id="sparse-missing-crate"),
    pytest.param("missing-crate", ("/Cargo.toml", "/README.md"), 0, 0, id="sparse-workspace-root-only"),
    pytest.param("records-head", ("/docs/",), 0, 0, id="sparse-records-head"),
    pytest.param("partner-base", ("/docs/",), 0, 0, id="sparse-partner-base-before-scratch"),
    pytest.param("failing-check", ("/docs/",), 3, 2, id="sparse-failing-check"),
    pytest.param("cctao", ("/docs/",), 0, 0, id="sparse-cctao-own-diff"),
    pytest.param("in-place", (), 0, 0, id="full-in-place"),
    pytest.param("local-changes", ("/docs/",), 0, 2, id="sparse-local-changes"),
    pytest.param("no-request", ("/docs/",), 0, 5, id="sparse-no-request"),
    pytest.param("check-fails", ("/docs/",), 5, 5, id="sparse-check-fails"),
    pytest.param("rules-missing", ("/docs/",), 0, 2, id="sparse-rules-missing"),
    pytest.param("cleanup-fails", ("/docs/",), 0, 0, id="sparse-cleanup-fails"),
    pytest.param("not-registered", ("/docs/",), 0, 0, id="sparse-tree-not-registered"),
    pytest.param("failed-clone", ("/docs/",), 0, 2, id="sparse-failed-clone"),
])
def test_tool_check_full_tree(tmp_path, monkeypatch, capsys, case, sparse, check_exit, expected):
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    for key, value in {
        "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_SSH_COMMAND": "",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("PATH", os.environ["PATH"])
    scratch = tmp_path / "tmp"
    scratch.mkdir()
    monkeypatch.setenv("TMPDIR", str(scratch))
    monkeypatch.setattr(tempfile, "tempdir", None)
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "crate").mkdir()
    (repo / "crate/lib.rs").write_text("pub fn base() {}\n")
    (repo / "Makefile").write_text("all:\n\t@true\n")
    (repo / "Cargo.toml").write_text('[workspace]\nmembers = ["crate"]\n')
    (repo / "README.md").write_text("readme\n")
    if case != "rules-missing":
        (repo / "tao.toml").write_text("")
    for args in (("init", "-b", "main"), ("add", "."), ("commit", "-m", "base")):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)
    base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()
    (repo / "team-root.toml").write_text('setting = "team"\n')
    (repo / "stray-root.txt").write_text("local only\n")
    top = tmp_path / "request"
    subprocess.run(["git", "worktree", "add", "-b", "request", str(top)], cwd=repo,
                   check=True, capture_output=True, text=True)
    (top / "docs").mkdir()
    (top / "docs/change.txt").write_text("request change\n")
    for args in (("add", "docs/change.txt"), ("commit", "-m", "request")):
        subprocess.run(["git", *args], cwd=top, check=True, capture_output=True, text=True)
    (repo / "zone-tip-only.txt").write_text("zone tip\n")
    for args in (("add", "zone-tip-only.txt"), ("commit", "-m", "zone tip")):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)
    zone_head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()
    if sparse:
        subprocess.run(["git", "sparse-checkout", "set", "--no-cone", *sparse], cwd=top,
                       check=True, capture_output=True, text=True)
        assert not (top / "crate").exists()
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=top, check=True, capture_output=True, text=True).stdout.strip()
    tree = subprocess.run(["git", "rev-parse", "HEAD^{tree}"], cwd=top, check=True, capture_output=True, text=True).stdout.strip()
    assert len({base, head, zone_head}) == 3
    if case == "local-changes":
        (top / "docs/local.txt").write_text("untracked\n")
        (top / "docs/change.txt").write_text("uncommitted\n")
    observed = tmp_path / "observed.json"
    script = tmp_path / "check.py"
    script.write_text(
        f"#!{sys.executable}\n"
        "import json, os, pathlib, subprocess, sys\n"
        "'--version' in sys.argv and sys.exit(print('cctao 0.0.0') or 0)\n"
        "crate =pathlib.Path('crate/lib.rs').is_file()\n"
        "root = pathlib.Path('team-root.toml')\n"
        "change = pathlib.Path('docs/change.txt')\n"
        f"pathlib.Path({str(observed)!r}).write_text(json.dumps({{"
        "'folder': os.getcwd(), 'crate': crate, "
        f"'worktrees': subprocess.check_output(['git', '-C', {str(repo)!r}, 'worktree', 'list', '--porcelain'], text=True), "
        "'head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(), "
        "'zone_tip': pathlib.Path('zone-tip-only.txt').exists(), "
        "'makefile': pathlib.Path('Makefile').is_file(), "
        "'stray': pathlib.Path('stray-root.txt').exists(), "
        "'local': pathlib.Path('docs/local.txt').exists(), "
        "'root': root.read_text() if root.is_file() else None, "
        "'change': change.read_text() if change.is_file() else None, "
        "'argv': sys.argv[1:], 'paths_exist': [pathlib.Path(p).exists() for p in sys.argv[8:]]}))\n"
        f"code = {check_exit} if {case == 'cctao'!r} or crate else 5\n"
        "print(json.dumps({'exit': code, 'findings': []}))\n"
        "sys.exit(code)\n"
    )
    script.chmod(0o755)
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f"repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path))}\nbase = \"main\"\n"
        f"[land]\nenabled = true\nroot_files = [\"Makefile\", \"team-root.toml\"]\n"
        + ("" if case in ("cctao", "rules-missing") else
           f"check_command = {json.dumps([str(script)] + (['{base}'] if case == 'partner-base' else []))}\n")
    )
    trace = tmp_path / "git-trace.jsonl"
    if case == "local-changes":
        monkeypatch.setenv("GIT_TRACE2_EVENT", str(trace))
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    ports.home = tmp_path / "home"
    if case == "cleanup-fails":
        discard = ports.files.discard_folder
        failures = []

        def fail_discard_once(path):
            discard(path)
            if Path(path).name.startswith("dan-tool-check-") and not failures:
                failures.append(Path(path))
                raise OSError("scratch discard failed")

        monkeypatch.setattr(ports.files, "discard_folder", fail_discard_once)
    if case == "failed-clone":
        def fail_clone(*args):
            raise GitError("clone failed")
        monkeypatch.setattr(ports.git_history, "clone_for_checks", fail_clone)
    if case in ("cctao", "rules-missing"):
        monkeypatch.setattr(ports, "find_tool", lambda name: (str(script), ("PATH", "home")))
    team = ports.team(manifest)
    record = {"wo": "R", "tree": str(top), "zone_boundary": base}
    if case == "partner-base":
        record["zone"] = "land"
        monkeypatch.setattr(ports, "request_partners", lambda team, zone, wo: ["shared"])
        monkeypatch.setattr(ports, "wuji_base", lambda tree: zone_head if Path(tree).resolve() == top.resolve()
                            and not list(scratch.glob("dan-tool-check-*")) else None)
    team.save_wo(record)
    before = subprocess.check_output(["git", "-C", str(repo), "worktree", "list", "--porcelain"], text=True)

    result = tool_check(ports, team, top, None if case == "no-request" else "R", [])
    assert result == expected
    if case == "local-changes":
        monkeypatch.delenv("GIT_TRACE2_EVENT")
        output = capsys.readouterr().out
        assert "uncommitted changes in" in output
        assert "tool-check: clean" not in output.splitlines()
        assert not observed.exists()
        record = team.dir / "checks/R.jsonl"
        assert not record.exists() or not record.read_text().strip()
        events = [json.loads(line) for line in trace.read_text().splitlines()]
        starts = [event["argv"] for event in events if event["event"] == "start"]
        assert starts
        assert not any("worktree" in argv and "add" in argv for argv in starts)
    after = subprocess.check_output(["git", "-C", str(repo), "worktree", "list", "--porcelain"], text=True)
    assert after == before
    worktrees = after.splitlines()
    assert {Path(line.removeprefix("worktree ")).resolve() for line in worktrees
            if line.startswith("worktree ")} == {repo.resolve(), top.resolve()}
    assert not list(scratch.glob("dan-tool-check-*"))
    if expected == 0 and case != "local-changes":
        row = json.loads((team.dir / "checks/R.jsonl").read_text().splitlines()[-1])
        assert row["commit"] == head
        assert row["folder"] == str(top)
        assert row["tree"] == tree
        assert row["exit"] == 0
        if sparse:
            assert row["root_files"] == ["Makefile"]
        else:
            assert "root_files" not in row
    if case in ("rules-missing", "local-changes", "failed-clone"):
        assert not observed.exists()
        return
    seen = json.loads(observed.read_text())
    if case == "partner-base":
        assert zone_head in seen["argv"] and base not in seen["argv"]
    if case == "not-registered":
        assert not any(line.startswith("worktree ") and "dan-tool-check-" in line
                       for line in seen["worktrees"].splitlines())
    if case == "no-request":
        assert Path(seen["folder"]).resolve() == top.resolve()
        assert seen["crate"] is False
        return
    folder = Path(seen["folder"])
    if case == "cleanup-fails":
        faults = [json.loads(line) for line in fault_log_path(ports.home).read_text().splitlines()]
        assert len(faults) == 1
        assert faults[0]["reason"].startswith("full-tree-cleanup")
        assert failures == [folder.parent]
        assert faults[0]["folder"] == str(folder.parent)
    if sparse:
        assert folder.resolve().is_relative_to(scratch.resolve())
        assert not folder.exists()
        assert seen["head"] == head
        assert seen["zone_tip"] is False
        assert seen["stray"] is False
        assert seen["makefile"] is True
        assert seen["root"] is None
        assert seen["change"] == "request change\n"
    if case == "cctao":
        assert seen["argv"][7:] == ["docs/change.txt"]
        assert seen["paths_exist"] == [True]
    if case == "in-place":
        assert folder.resolve() == top.resolve()
    if case == "missing-crate":
        assert seen["crate"] is True
