# codechi:test zit
from dataclasses import replace
from pathlib import Path

import pytest
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.zone.cmd_check import cmd_check
from dan.zone.code_hash import code_hash
from dan.zone.guard_run import guard_run
from dan.zone.snapshot import snapshot


@pytest.mark.parametrize("location,d,owns,expected,suffix", [
    pytest.param("folder", "pkg", "", "<pkg/test_a.py><--wo><r1>", " pkg/test_a.py --wo r1", id="request"),
    pytest.param("repo", "pkg", "", "<pkg>", " pkg", id="plain-repo"),
    pytest.param("folder", ".", "", "<pkg/test_a.py><--wo><r1>", " pkg/test_a.py --wo r1", id="request-no-paths"),
    pytest.param("folder", ".", "pkg/test_a.py", "<pkg/test_a.py><--wo><r1>", " pkg/test_a.py --wo r1", id="request-owns-match"),
    pytest.param("folder", ".", "missing/*", "<pkg/test_a.py><--wo><r1>", " pkg/test_a.py --wo r1", id="request-owns-unmatched"),
])
def test_check_arguments(check_repo, location, d, owns, expected, suffix):
    checkout, folder, log, _ = check_repo
    if location == "folder":
        checkout.ports = replace(checkout.ports, cwd=folder)
    if owns:
        checkout.ports.env[env_name("CODETEAM_OWNS")] = owns
    result = checkout.run(cmd_check, d)
    assert result.returncode == 0, result.stdout + result.stderr
    assert log == [expected]
    assert result.stdout.splitlines()[-1] == f"zone-check: clean (check-args{suffix})"


@pytest.mark.parametrize("change,keys,expected_argv,refused", [
    pytest.param("none", ("one pkg/test_a.py", "one pkg/test_b.py"),
                 ["<pkg/test_a.py><--wo><r1>"], False, id="unchanged-two-dirs"),
    pytest.param("commit", ("one pkg/test_a.py", "one pkg/test_a.py", "one pkg/test_a.py"),
                 ["<pkg/test_a.py><--wo><r1>", "<pkg/test_a.py><pkg/test_b.py><--wo><r1>"], False, id="committed-change"),
    pytest.param("moved-base", ("one pkg/test_a.py", "one pkg/test_a.py"),
                 ["<pkg/test_a.py><--wo><r1>", "<pkg/test_a.py><--wo><r1>"], False, id="moved-base"),
    pytest.param("cctao-changed", ("one pkg/test_a.py", "one pkg/test_a.py"),
                 ["<pkg/test_a.py><--wo><r1>", "<pkg/test_a.py><--wo><r1>"], False, id="cctao-changed"),
    pytest.param("cctao-missing", ("one pkg/test_a.py", "one pkg/test_a.py"),
                 ["<pkg/test_a.py><--wo><r1>", "<pkg/test_a.py><--wo><r1>"], False, id="cctao-missing"),
    pytest.param("fail", ("one pkg/test_a.py", "one pkg/test_a.py"),
                 ["<pkg/test_a.py><--wo><r1>", "<pkg/test_a.py><--wo><r1>"], True, id="failed-check"),
    pytest.param("empty", ("one pkg/test_a.py", "one pkg/test_b.py"), [], False, id="empty-own-diff"),
    pytest.param("delete", ("one pkg/test_a.py", "one pkg/test_b.py"),
                 ["<pkg/test_a.py><--wo><r1>"], False, id="deleted-file"),
    pytest.param("no-base", ("one pkg/test_a.py", "one pkg/test_a.py"),
                 ["<pkg/test_a.py><--wo><r1>"], False, id="unreadable-base"),
    pytest.param("dirty", ("one pkg/test_a.py", "one pkg/test_a.py"),
                 ["<pkg/test_a.py><--wo><r1>", "<pkg/test_a.py><--wo><r1>"], False, id="uncommitted-edit"),
    pytest.param("new", ("one pkg/test_c.py", "one pkg/test_c.py"),
                 ["<pkg/test_c.py><--wo><r1>", "<pkg/test_c.py><--wo><r1>"], False, id="new-uncommitted-file"),
])
def test_guard_run_request_check(check_repo, change, keys, expected_argv, refused):
    checkout, folder, log, status = check_repo
    p = replace(checkout.ports, cwd=folder)
    if change == "fail":
        status[0] = 1
    if change == "moved-base":
        intermediate = p.git.resolve(str(folder))
        p.files.write_atomic(folder / "pkg/test_a.py", "a = 3\n")
        p.git.working(str(folder)).files["pkg/test_a.py"] = b"a = 3\n"
        p.git.stage(str(folder))
        p.git.commit(str(folder), "edit a again")
    if change == "cctao-missing":
        p.proc.programs["cctao"] = lambda call: (0, Result(1))
    if change == "empty":
        p.git.checkout(str(folder), "refs/heads/zone/pkg", detached=True)
        p.files.write_atomic(folder / "pkg/test_a.py", "a = 1\n")
        p.proc.programs["cctao"] = lambda call: pytest.fail("cctao --version read on an empty own diff")
    if change == "delete":
        p.files.remove(folder / "pkg/test_b.py")
        del p.git.working(str(folder)).files["pkg/test_b.py"]
        p.git.stage(str(folder))
        p.git.commit(str(folder), "delete b")
    if change == "no-base":
        git_dir = Path(p.git.git_dir(str(folder)))
        p.files.write_atomic(git_dir / "wuji-folder.json", '{"kind": "request", "zone": "missing"}')
    if change == "dirty":
        p.files.write_atomic(folder / "pkg/test_a.py", "a = 3\n")
        p.git.working(str(folder)).files["pkg/test_a.py"] = b"a = 3\n"
    if change == "new":
        p.files.write_atomic(folder / "pkg/test_c.py", "c = 1\n")
        p.git.working(str(folder)).files["pkg/test_c.py"] = b"c = 1\n"
    results = []
    for index, key in enumerate(keys):
        if index == 1 and change == "commit":
            p.files.write_atomic(folder / "pkg/test_b.py", "b = 2\n")
            p.git.working(str(folder)).files["pkg/test_b.py"] = b"b = 2\n"
            p.git.stage(str(folder))
            p.git.commit(str(folder), "edit b")
        if index == 1 and change == "moved-base":
            p.git.update_ref(str(folder), "refs/heads/zone/pkg", intermediate)
        if index == 1 and change == "cctao-changed":
            p.proc.programs["cctao"] = lambda call: (0, Result(0, stdout=b"cctao 1.1.0\n"))
        tree_hash = code_hash(folder, None, snapshot(folder, ports=p), ports=p)
        results.append(guard_run(folder, key, tree_hash, False, ports=p))
    if refused:
        assert all(isinstance(result, str) and result for result in results)
    else:
        assert results == [None] * len(keys)
    assert log == expected_argv


def test_guard_run_compound_check_rejects_syntax_error(compound_check_repo):
    checkout, folder, calls = compound_check_repo
    p = replace(checkout.ports, cwd=folder)
    tree_hash = code_hash(folder, None, snapshot(folder, ports=p), ports=p)
    result = guard_run(folder, "one pkg/test_a.py", tree_hash, False, ports=p)
    assert calls == [["pkg/test_a.py", "pkg/test_b.py", "--wo", "r1"]]
    assert isinstance(result, str) and "REFUSED" in result
