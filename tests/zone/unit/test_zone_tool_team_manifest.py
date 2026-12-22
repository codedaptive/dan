# codechi:test zut
from dan.paths.env_name import env_name
from dan.zone import configured_manifest as module

import pytest
from dan.fakes.ccjin import Check
from dan.model.errors import JinError
from dan.testing.zone import Checkout
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.cmd_test_one import cmd_test_one
from dan.zone.cmd_test_run import cmd_test
from dan.zone.cmd_test_status import cmd_test_status
from dan.zone.new_job import new_job
from dan.zone.read_jobs import read_jobs


@pytest.mark.parametrize("filename,contents,expected,error", [
    pytest.param("missing.toml", None, None, "No such file or directory", id="missing-file"),
    pytest.param("bad.toml", "= =", None, "Invalid statement", id="bad-toml"),
    pytest.param(None, None, None, None, id="unset"),
    pytest.param("", None, None, None, id="empty"),
    pytest.param("good.toml", 'name = "team"', {"name": "team"}, None, id="good"),
])
def test_team_manifest(monkeypatch, zone_ports, tmp_path, capsys, filename, contents, expected, error):
    monkeypatch.setattr(module, "_reported", False)
    path = tmp_path / filename if filename else None
    if contents is not None:
        zone_ports.files.write_atomic(path, contents)
    environ = {} if filename is None else {env_name("CODETEAM_MANIFEST"): str(path) if path else ""}

    assert module.configured_manifest(environ, ports=zone_ports) == expected
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == (1 if error else 0)
    if error:
        assert str(path) in lines[0]
        assert error in lines[0]
        environ = {env_name("CODETEAM_MANIFEST"): str(tmp_path / "other-missing.toml")}
    assert module.configured_manifest(environ, ports=zone_ports) == expected
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("command,args,code,level", [
    pytest.param(cmd_test_one, ["."], 0, None, id="test-one-root"),
    pytest.param(cmd_test_one, ["pkg"], 0, None, id="test-one-zone"),
    pytest.param(cmd_test_one, ["pkg/rust"], 0, None, id="test-one-rust"),
    pytest.param(cmd_test_one, ["pkg/tests/test_a.py"], 5, "zit", id="test-one-zit-file"),
    pytest.param(cmd_test_one, ["pkg/tests/test_b.py"], 5, "zut", id="test-one-zut-file"),
    pytest.param(cmd_test_one, ["pkg/tests/integration/test_c.py"], 5, "zit", id="test-one-headerless-integration"),
    pytest.param(cmd_test_one, ["pkg/tests"], 5, "zut", id="test-one-folder"),
    pytest.param(cmd_job_submit, ["--class", "dev", "--wait", "0", "--scope", "pkg/tests/test_a.py",
                                "--", "pytest"], 5, "zit", id="submit-scoped-file"),
    pytest.param(cmd_test, ["--scope", "pkg/tests/test_a.py", "--", "x"], 5, "zit", id="test-scoped-file"),
])
def test_jin_team_target(zone_ports, capsys, command, args, code, level):
    p = zone_ports
    path = p.cwd / "team.toml"
    p.files.write_text(path, "[land]\njin = 2\n")
    p.env.update({
        env_name("CODETEAM_MANIFEST"): str(path),
        env_name("CODETEAM_ZONE"): "pkg",
        "PATH": "/job/tools",
        env_name("CODETEAM_BUILDQ_LAUNCH"): "absent",
        env_name("CODETEAM_WARMING"): "1",
    })
    p.which = lambda name, path: path + "/" + name if path == "/job/tools" and name == "ccjin" else None
    p.jin.tests["case"] = Check(("pkg",), lambda files: files["pkg/x"] == "ok")
    p.jin.files["pkg/x"] = "ok"
    p.files.ensure_folder(p.cwd / "pkg/tests/integration")
    p.files.write_text(p.cwd / "pkg/tests/integration/test_c.py", "pass\n")
    p.files.write_text(p.cwd / "pkg/tests/test_a.py", "# codechi:test zit\n")
    p.files.write_text(p.cwd / "pkg/tests/test_b.py", "# codechi:test zut\n")

    assert command(args, ports=p) == code
    if level is None:
        assert p.jin.calls == [("prove", p.cwd, "zut", None, None, p.env)]
    else:
        assert not p.jin.calls
        assert not p.files.exists(p.queue)
        lines = capsys.readouterr().err.splitlines()
        assert len(lines) == 1
        assert f"ccjin prove --level {level}" in lines[0]


@pytest.mark.parametrize("case,joins,wait", [
    pytest.param("queued", True, False, id="queued-same-worktree"),
    pytest.param("running", True, False, id="running-same-worktree"),
    pytest.param("other-worktree", False, False, id="other-worktree"),
    pytest.param("landing", False, False, id="landing-at-non-wo-path"),
    pytest.param("other-class", False, False, id="other-class"),
    pytest.param("stopped", False, False, id="stopped"),
    pytest.param("without-env", True, False, id="existing-without-env"),
    pytest.param("queued", True, True, id="wait-on-existing-ticket"),
])
def test_jin_submit_joins_proof(zone_ports, capsys, case, joins, wait):
    p = zone_ports
    path = p.cwd / "team.toml"
    p.files.write_text(path, "[land]\njin = 2\n")
    p.env.update({
        env_name("CODETEAM_MANIFEST"): str(path),
        env_name("CODETEAM_ZONE"): "pkg",
        "PATH": "/job/tools",
        env_name("CODETEAM_BUILDQ_LAUNCH"): "absent",
        env_name("CODETEAM_WARMING"): "1",
    })
    p.which = lambda name, path: path + "/" + name if path == "/job/tools" and name == "ccjin" else None
    ticket = "20200101-000000-123456"
    options = {"class": "dev", "key": "different", "cmd": ["other"], "flags": [], "wait": None}
    job = new_job(p.cwd, options, ports=p)
    job["ticket"] = ticket
    if case in ("running", "stopped"):
        job.update(state="running", started=p.clock.now())
    if case == "other-worktree":
        job["worktree"] = str(p.cwd / "other")
    if case == "landing":
        assert not {"wo", "requests", "zwt", "zone", "zones"}.intersection(p.cwd.parts)
        assert p.cwd.name != "jj-integration"
        job["env"][env_name("CODETEAM_LANDING")] = "1"
    if case == "other-class":
        job["class"] = "land"
    if case == "stopped":
        job["stopped"] = p.clock.now()
    if case == "without-env":
        del job["env"]
    p.files.ensure_folder(p.queue)
    p.rules.store_job(p, p.queue, ticket, job)

    args = ["--class", "dev", *(["--wait", "5"] if wait else []), "--", "pytest"]
    assert cmd_job_submit(args, ports=p) == (4 if wait else 0)
    output = capsys.readouterr().out.strip()
    assert len(read_jobs(p.queue, ports=p)) == (1 if joins else 2)
    if wait:
        assert output.splitlines()[-1] == f"WAITING: zone-tool job wait {ticket}"
    else:
        assert (output == ticket) == joins


@pytest.mark.parametrize("case,code", [
    pytest.param("proven", 0, id="proven"),
    pytest.param("not-proven", 1, id="not-proven"),
    pytest.param("fault", 2, id="fault"),
    pytest.param("rev-other", 2, id="rev-other"),
    pytest.param("rev-head-clean", 1, id="rev-head-clean"),
    pytest.param("rev-head-dirty", 2, id="rev-head-dirty"),
    pytest.param("proven-bare", 0, id="proven-bare"),
    pytest.param("nameless", 2, id="nameless"),
    pytest.param("named-dup-owns", 1, id="named-dup-owns"),
])
def test_jin_team_status(zone_ports, capsys, monkeypatch, case, code):
    p = zone_ports
    path = p.cwd / "team.toml"
    p.files.write_text(path, "[land]\njin = 2\n")
    p.env.update({env_name("CODETEAM_MANIFEST"): str(path), env_name("CODETEAM_ZONE"): "pkg", "PATH": "/job/tools"})
    if case in ("nameless", "named-dup-owns"):
        named = '[[lanes]]\nname = "pkg"\nowns = ["pkg", "lib/pkg"]\n[lanes.jin_checks]\nunit = ["pkg-unit"]\n' if case == "named-dup-owns" else ""
        p.files.write_text(path, '[land]\njin = 2\n' + named + '[[lanes]]\nowns = ["pkg", "lib/pkg"]\n[lanes.jin_checks]\nunit = ["pkg-unit"]\n')
        p.env[env_name("CODETEAM_OWNS")] = "pkg:lib/pkg"
    if case == "proven":
        p.jin.proven_answer.update(exit=0, findings=[], receipts=["receipt abc"])
    if case == "proven-bare":
        p.jin.proven_answer = {"exit": 0, "findings": []}
    if case == "fault":
        def fail(*args, **kwargs):
            raise JinError("read unavailable")
        monkeypatch.setattr(p.jin, "proven", fail, raising=False)
    if case in ("rev-head-clean", "rev-head-dirty"):
        checkout = Checkout(p, {"pkg/x": "ok"})
        if case == "rev-head-dirty":
            p.git.working(checkout.repo).files["pkg/x"] = b"changed"
        else:
            p.jin.proven_answer["receipts"] = ["receipt abc"]
    args = ["HEAD"] if case.startswith("rev-head-") else ["nosuch"] if case == "rev-other" else []
    assert cmd_test_status(args, ports=p) == code
    output = capsys.readouterr()
    lines = (output.out + output.err).splitlines()
    assert not any(call[0] == "prove" for call in p.jin.calls)
    if case in ("proven", "not-proven", "rev-head-clean", "named-dup-owns"):
        assert p.jin.calls == [("proven", p.cwd, "zut", "pkg", p.env)]
        assert output.out.splitlines()[0] == ("proven" if case == "proven" else "not proven")
        if case == "named-dup-owns":
            assert "has jin_checks but no name" not in output.err
        else:
            assert ("receipt abc" if case == "proven" else "not proven: no receipt") in output.out
        if case == "rev-head-clean":
            assert output.out.splitlines() == ["not proven", "receipt abc", "not proven: no receipt"]
    elif case == "proven-bare":
        assert p.jin.calls == [("proven", p.cwd, "zut", "pkg", p.env)]
        assert output.out.splitlines() == ["proven"]
    elif case == "nameless":
        assert output.err == "ccjin: lane with owns pkg:lib/pkg has jin_checks but no name\n"
        assert not p.jin.calls
    else:
        assert len(lines) == 1
        assert ("read unavailable" if case == "fault" else "clean tree" if case == "rev-head-dirty" else "nosuch") in lines[0]
        assert not p.jin.calls
