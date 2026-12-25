# codechi:test zit
"""Companion commands use the session's fake process, files and time."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.terminals import FakeTerminals
from dan.model.jobs import OLD_PREFIX, PREFIX
from dan.model.process import Result
from dan.model.question_record import QuestionRecord
from dan.runtime.check_team.setup import runner_checks
from dan.runtime.check_team.versions import tool_versions
from dan.runtime.continue_tool import owner_refused, teams
from dan.runtime.own import Own
from dan.runtime.question import Question
from dan.runtime.type_all import TypeAll


@pytest.mark.parametrize("loaded", [(), (PREFIX,), (OLD_PREFIX,), (PREFIX, OLD_PREFIX)])
def test_check_runner_labels(loaded):
    queries = []
    labels = {f"{prefix}.codeteam-land.demo" for prefix in loaded}
    rows = runner_checks("demo", lambda label: queries.append(label) or label in labels)
    assert [row[0] for row in rows] == [bool(loaded), False]
    assert [row[1].split()[1] for row in rows] == ["queue-run", "validate-run"]
    assert queries == [f"{prefix}.codeteam-{runner}.demo" for runner in ("land", "validate")
                       for prefix in ((PREFIX,) if runner == "land" and PREFIX in loaded else (PREFIX, OLD_PREFIX))]


@pytest.mark.parametrize("version,expected", [("0.2.0", "is behind v0.10.0"), ("0.10.0", "is current (v0.10.0)"),
                                              ("unavailable", "installed unknown, newest v0.10.0")])
def test_tool_versions(runtime_session, shared_files, tmp_path, capsys, version, expected):
    ports = runtime_session.ports
    ports.root = tmp_path
    ports.expand = runtime_session.expand
    shared_files.ensure_folder(tmp_path / "teams")
    shared_files.write_text(tmp_path / "teams/a.toml", 'repo="/repo"\ntools=["ccjin", "dup"]')
    shared_files.write_text(tmp_path / "teams/b.toml", 'repo="/repo"\ntools=["dup"]')
    shared_files.write_text(tmp_path / "teams/bad.toml", "invalid")
    ports.find_tool = lambda name: (name, ())
    ports.proc.programs["ccjin"] = lambda call: (0, Result(0, version.encode()))
    ports.proc.programs["git"] = lambda call: (0, Result(0, b"v0.2.0\nv0.10.0\nexperimental\n"))
    tool_versions(ports)
    out = capsys.readouterr().out
    assert expected in out and "dup named by more than one manifest" in out
    assert "bad.toml unreadable" in out and "FIX" not in out


@pytest.mark.parametrize("argv,ok", [([], False), (["ssh", "peer"], True), (["/usr/bin/ssh"], True),
    (["/usr/bin/timeout", "1.5m", "ssh", "peer"], True), (["timeout", "5", "ssh"], False),
    (["/usr/bin/timeout", "--help", "ssh"], False), (["/usr/bin/timeout", "5"], False),
    (["/usr/bin/timeout", "1", "sh"], False), (["/tmp/ssh"], False)])
def test_owned_command_admission(runtime_session, argv, ok):
    own = Own(runtime_session.ports)
    own.SSH = "/usr/bin/ssh"
    original = list(argv)
    assert (own.refused(argv) is None) is ok
    if ok:
        assert own.command(argv) == [own.SSH if a == "ssh" else a for a in original]
        assert argv == original


@pytest.mark.parametrize("rejected", [["/tmp/ssh"], ["/bin/sh", "-c", "x"],
                                      ["/usr/bin/timeout", "5", "/bin/sh"], ["/usr/bin/timeout"]])
def test_owned_entry(runtime_session, capsys, rejected):
    ports = runtime_session.ports
    own = Own(ports)
    own.SSH = "/usr/bin/ssh"
    ports.proc.programs[own.SSH] = lambda call: (0, Result(len(call.argv)))
    ports.waitpid = lambda pid, flags: (pid, ports.proc.wait(pid) << 8)
    assert own.main(rejected) == 2
    assert f"refused {own.refused(rejected)}" in capsys.readouterr().err
    assert not ports.proc.processes
    assert own.main(["ssh", "peer", "arg"]) == 3
    child, = ports.proc.processes.values()
    assert child.invocation.argv == (own.SSH, "peer", "arg")
    assert not capsys.readouterr().err


def test_owned_timeout(runtime_session):
    ports = runtime_session.ports
    own = Own(ports)
    own.SSH = "/usr/bin/ssh"
    ports.proc.programs["/usr/bin/timeout"] = lambda call: (int(call.argv[1]), Result(124))
    ports.waitpid = lambda pid, flags: (pid, ports.proc.wait(pid) << 8)
    assert own.main(["/usr/bin/timeout", "1", "ssh", "peer"]) == 124
    child, = ports.proc.processes.values()
    assert child.invocation.argv == ("/usr/bin/timeout", "1", own.SSH, "peer")


@pytest.mark.parametrize("status,expected", [(7 << 8, 7), (15, 143)])
def test_wait_retries_interrupted_child(runtime_session, status, expected):
    runtime_session.ports.waitpid = Mock(side_effect=[InterruptedError, (42, status)])
    assert Own(runtime_session.ports).exit_status(42) == expected


def test_question_options_and_recommendation(runtime_session):
    question = Question(runtime_session.ports)
    args = SimpleNamespace(id="7", problem="Which\n one?", option=["one", "two"], pick="two", detail="see  notes")
    assert question.ask_line(args, "today", "orc") == QuestionRecord(
        "7", "today", "orc", "Which one? | Options: (a) one; (b) two | Recommend: two | Detail: see notes")


@pytest.mark.parametrize("text", ["  ", "x|y", "a" * 201])
def test_question_invalid_option(runtime_session, text, capsys):
    with pytest.raises(SystemExit) as error:
        Question(runtime_session.ports).one_line(text, "option")
    assert error.value.code == 2
    assert capsys.readouterr().err.startswith("codeteam-question: option")


@pytest.mark.parametrize("case", ["dry", "pending", "forced", "old", "refused", "live"])
def test_type_all_exit_dialog(runtime_session, case):
    tool = TypeAll(runtime_session.ports)
    tool.identity_refused = Mock(return_value="unknown owner: 42" if case == "refused" else None)
    rt = SimpleNamespace(herdr=Mock())
    rec = {"stopping_at": 1, "exit_confirmed": case != "pending",
           "stop_reason": "asked" if case == "forced" else "sleep"} if case in ("pending", "forced", "old") else {}
    message, refused = tool.answer_exit_dialog(rt, SimpleNamespace(product="demo"),
        SimpleNamespace(agent="a", display="lane"), rec, case == "dry")
    assert refused == (case == "refused")
    assert ("left to the loop" in message) == (case in ("pending", "forced"))
    assert tool.identity_refused.called == (case in ("live", "old", "refused"))
    if case in ("live", "old"):
        rt.herdr.agent_send_keys.assert_called_once_with("a", "esc")
    else:
        rt.herdr.agent_send_keys.assert_not_called()


@pytest.mark.parametrize("addressed,dry_run,refused,obs,entries,output", [
    pytest.param(True, False, {}, {}, {("demo", "a"): "demo/lane (needs m4-tools-recorded-address)"},
                 "", id="addressed"),
    pytest.param(True, True, {}, {}, {("demo", "a"): "demo/lane (needs m4-tools-recorded-address)"},
                 "would not type into demo/lane: needs m4-tools-recorded-address\n", id="addressed-dry"),
    pytest.param(False, False, {}, {"a": ("absent", None, 0)}, {}, "", id="unaddressed"),
    pytest.param(True, False, {("demo", "a"): "demo/lane (refused: unknown owner: 42)"}, {},
                 {("demo", "a"): "demo/lane (refused: unknown owner: 42)"}, "", id="already-refused"),
])
def test_type_all_listed(runtime_session, capsys, addressed, dry_run, refused, obs, entries, output):
    terminals = FakeTerminals()
    term = terminals.run("a", "/", ["bash"], labels={"dan.team": "demo"})
    terminals.report(term.address, "idle")
    st = {"a": {"address": term.address, "started_at": 1, "previous_address": None, "reason": "mail",
                "parent": "", "ended_at": None, "exit_code": None}} if addressed else {"a": {}}
    team = SimpleNamespace(product="demo", sessions=lambda: [SimpleNamespace(key="a", display="lane")])
    rt = SimpleNamespace(terminals=terminals)
    assert TypeAll(runtime_session.ports).listed(rt, team, st, dry_run, refused) == obs
    assert refused == entries
    assert capsys.readouterr().out == output


@pytest.mark.parametrize("toml_line", [pytest.param('product=""', id="empty"),
                                       pytest.param("product=5", id="integer"),
                                       pytest.param("", id="absent"),
                                       pytest.param('product=["x"]', id="array"),
                                       pytest.param('product={name="x"}', id="table")])
def test_continue_teams_uses_manifest_stem(runtime_session, tmp_path, shared_files, toml_line):
    ports = runtime_session.ports
    ports.home = tmp_path
    shared_files.ensure_folder(tmp_path / "teams")
    shared_files.write_text(tmp_path / "teams/b.toml", f'worktree_root="{tmp_path}"\n{toml_line}')
    assert teams(ports) == {"b": tmp_path / "team"}


@pytest.mark.parametrize("case,product", [
    pytest.param("managed", "b", id="managed"),
    pytest.param("external", "b", id="external"),
    pytest.param("none", "b", id="none"),
    pytest.param("managed", "", id="managed-empty-product"),
])
def test_continue_checks_only_the_matching_session(runtime_session, tmp_path, shared_files, case, product):
    ports = runtime_session.ports
    ports.home, ports.log = tmp_path, tmp_path / "continue.log"
    shared_files.ensure_folder(tmp_path / "teams")
    shared_files.write_text(tmp_path / "teams/a.toml", 'product="a"')
    shared_files.write_text(tmp_path / "teams/b.toml", f'product="{product}"')
    record = {"identity": {"pid": 123}}
    seat = SimpleNamespace(key="cli")
    team = SimpleNamespace(session=lambda name: None if case == "none" else seat,
                           managed=lambda name: seat if case == "managed" else None,
                           load_state=Mock(return_value={"cli": record}), ports=ports)
    ports.open_team = Mock(return_value=team)
    ports.identity_refused = Mock(return_value=None)
    assert owner_refused(ports, None, "b", "cli") == (None if case == "managed" else "unknown owner: ?")
    ports.open_team.assert_called_once_with(str(tmp_path / "teams/b.toml"))
    if case == "managed":
        team.load_state.assert_called_once_with()
        ports.identity_refused.assert_called_once()
        assert ports.identity_refused.call_args.args[1:] == (seat, record, "continue")
        assert ports.identity_refused.call_args.args[2] is not record
    else:
        team.load_state.assert_not_called()
        ports.identity_refused.assert_not_called()
