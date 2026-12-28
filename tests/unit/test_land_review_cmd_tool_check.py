# codechi:test zit
import json
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import dan.landing.checks.command as subject
import pytest
from dan.fakes.team import RequestTeam
from dan.model.process import Result
from dan.landing.checks import record as checks_record
from dan.landing.findings import store as findings_store
from dan.testing.landing_jobs import isolate
from landing_cases import review_ports  # noqa: F401


@pytest.fixture
def setup(ports, monkeypatch, tmp_path):
    top = tmp_path / "top"
    ports.files.ensure_folder(top)
    ports.files.write_text((top / "tao.toml"), "")
    repo = tmp_path / "repo"
    ports.files.ensure_folder(repo)
    git = Mock(return_value=SimpleNamespace(returncode=0, stdout=str(top) + "\n", stderr=""))
    cctao = Mock(return_value=SimpleNamespace(returncode=0, stdout='{"exit":0,"findings":[]}', stderr=""))
    recorder = Mock(return_value=["W#1"])
    tool_check_recorder = Mock()
    key = Mock(return_value="W")
    base = Mock(return_value="base-sha")
    monkeypatch.setattr(subject, "tool_check_base", lambda deps, *a, **kw: base(*a, **kw))

    def rev_parse(request):
        result = git(list(request.argv))
        return 0, Result(result.returncode, result.stdout.encode(), result.stderr.encode())

    ports.proc.programs["git"] = rev_parse
    ports.git = Mock(return_value=SimpleNamespace(returncode=0, stdout="head\n", stderr=""))
    ports.proc.run = Mock(wraps=ports.proc.run)
    ports.which = Mock(return_value="/opt/homebrew/bin/git-lfs")
    ports.missing_root_files = lambda team, top: [
        f for f in team.c("root_files", []) if ports.files.exists(team.repo / f) and not ports.files.exists(top / f)
    ]
    monkeypatch.setattr(subject, "off_merge", lambda *a, **kw: None)
    monkeypatch.setattr(subject, "check_key", lambda *a, **kw: {"rules_hash": None, "cctao_version": None})
    monkeypatch.setattr(subject, "record_tool_check", tool_check_recorder)
    monkeypatch.setattr(subject, "cctao_check_run", lambda deps, *a, **kw: cctao(*a, **kw))
    monkeypatch.setattr(subject, "tool_check_key", lambda deps, *a, **kw: key(*a, **kw))
    monkeypatch.setattr(subject, "record_tool_findings", lambda deps, *a, **kw: recorder(*a, **kw))
    team = SimpleNamespace(repo=repo, c=lambda key, default: default, wo_file=lambda wo: tmp_path / "wo" / f"{wo}.json")
    return SimpleNamespace(
        ports=ports,
        git=git,
        cctao=cctao,
        recorder=recorder,
        tool_check_recorder=tool_check_recorder,
        key=key,
        base=base,
        top=top,
        team=team,
        args=SimpleNamespace(wo=None, paths=["app/a.py"]),
    )


def invoke(s):
    with pytest.raises(SystemExit) as exc:
        subject.cmd_tool_check(s.ports, s.team, s.args)
    return exc.value.code


@pytest.mark.parametrize(
    "code,expected,last",
    [
        (0, 0, None),
        (1, 0, "tool-check: passes; rule findings warn (recorded: W#1)"),
        (3, 2, None),
        (4, 0, "tool-check: passes with security findings only (recorded: W#1)"),
        (5, 5, None),
        (-9, 2, None),
    ],
)
def test_exit_code_mapping_and_recorder(setup, capsys, code, expected, last):
    findings = (
        [{"severity": "error", "path": "app/a.py", "line": 7, "rule": "q1", "what": "bad", "kind": "quality"}]
        if code == 1
        else []
    )
    report = json.dumps({"exit": code, "findings": findings})
    setup.cctao.return_value = SimpleNamespace(returncode=code, stdout=report, stderr="cctao stderr")
    assert invoke(setup) == expected
    output = capsys.readouterr()
    assert output.err == ""
    if code in (1, 4):
        setup.key.assert_called_once_with(setup.team, setup.top, None)
        setup.recorder.assert_called_once_with(setup.team, report, "W", rules="tao.toml")
        assert output.out.splitlines()[-1] == last
    elif code == 0:
        setup.recorder.assert_not_called()
        assert output.out == "tool-check: clean\n"
    else:
        setup.recorder.assert_not_called()
        assert output.out.splitlines() == [
            f"  {report}",
            "  cctao stderr",
            f"tool-check: REFUSED: the check could not run: cctao exited {code}",
        ]
    argv = ["git", "rev-parse", "--show-toplevel"]
    setup.git.assert_called_once_with(argv)
    setup.ports.proc.run.assert_called_once_with(argv, cwd=None, env=None, stdin=None)
    setup.base.assert_called_once_with(setup.team, setup.top)
    setup.cctao.assert_called_once_with(setup.top, ["app/a.py"], "tao.toml", "base-sha")


@pytest.mark.parametrize(
    "code, report",
    [
        pytest.param(4, '{"exit":0}', id="mismatch"),
        pytest.param(1, '{"exit":true}', id="boolean"),
        pytest.param(1, "[]", id="list"),
        pytest.param(1, "not json", id="invalid-json"),
        pytest.param(1, '{"exit":1,"findings":[]}', id="one-no-rule-error"),
        pytest.param(
            1,
            '{"exit":1,"findings":[{"severity":"error","path":"app/a.py","line":3,"rule":"s1","what":"leak","kind":"security"}]}',
            id="one-security-only",
        ),
        pytest.param(0, "not json", id="zero-invalid-json"),
        pytest.param(0, "[]", id="zero-list"),
        pytest.param(0, '{"exit": 4}', id="zero-mismatch"),
        pytest.param(6, "not json", id="six-invalid-json"),
        pytest.param(6, "[]", id="six-list"),
        pytest.param(6, '{"exit":4,"findings":[],"covers_nothing":[{"rule":"empty"}]}', id="six-mismatch"),
        pytest.param(6, '{"exit":true,"findings":[],"covers_nothing":[{"rule":"empty"}]}', id="six-boolean"),
        pytest.param(6, '{"exit":6,"findings":[]}', id="six-covers-nothing-missing"),
        pytest.param(6, '{"exit":6,"findings":[],"covers_nothing":[]}', id="six-covers-nothing-empty"),
        *[
            pytest.param(
                6,
                json.dumps({"exit": 6, "findings": findings, "covers_nothing": [{"rule": "empty", "engine": "ruff"}]}),
                id=row_id,
            )
            for row_id, findings in [
                (
                    "six-quality-error",
                    [
                        {
                            "severity": "error",
                            "path": "app/a.py",
                            "line": 7,
                            "rule": "r1",
                            "what": "bad",
                            "kind": "quality",
                        }
                    ],
                ),
                (
                    "six-quality-error-null-line",
                    [
                        {
                            "severity": "error",
                            "path": "app/a.py",
                            "line": None,
                            "rule": "r1",
                            "what": "bad",
                            "kind": "quality",
                        }
                    ],
                ),
                (
                    "six-security-then-quality",
                    [
                        {
                            "severity": "error",
                            "path": "app/a.py",
                            "line": 3,
                            "rule": "s1",
                            "what": "leak",
                            "kind": "security",
                        },
                        {
                            "severity": "error",
                            "path": "app/b.py",
                            "line": 7,
                            "rule": "q1",
                            "what": "bad",
                            "kind": "quality",
                        },
                    ],
                ),
            ]
        ],
    ],
)
def test_bad_report_cannot_run(setup, capsys, code, report):
    """A bad report prints cctao's output and refuses without recording."""
    setup.cctao.return_value = SimpleNamespace(returncode=code, stdout=report, stderr="diagnostic")
    assert invoke(setup) == 2
    setup.key.assert_not_called()
    setup.recorder.assert_not_called()
    lines = capsys.readouterr().out.splitlines()
    assert lines[:-1] == [f"  {report}", "  diagnostic"]
    assert lines[-1].startswith("tool-check: REFUSED: the check could not run: ")


@pytest.mark.parametrize(
    "stdout, stderr, shown",
    [
        pytest.param(
            "not json",
            "tar: Write error\nengine aborted",
            ["  not json", "  tar: Write error", "  engine aborted"],
            id="non-json-stderr-text",
        ),
    ],
)
def test_non_json_report_is_tool_fault(setup, capsys, stdout, stderr, shown):
    setup.cctao.return_value = SimpleNamespace(returncode=1, stdout=stdout, stderr=stderr)
    assert invoke(setup) == 2
    assert capsys.readouterr().out.splitlines() == [
        *shown,
        "tool-check: REFUSED: the check could not run: cctao's report is not a JSON object with exit 1 (tool fault)",
    ]


@pytest.mark.parametrize(
    "code,error",
    [(4, ValueError("bad report")), (1, ValueError("bad report")), (1, OSError("disk"))],
    ids=["security-value", "quality-value", "quality-oserror"],
)
def test_recorder_failure_cannot_run(setup, capsys, code, error):
    setup.cctao.return_value = SimpleNamespace(
        returncode=code, stdout=json.dumps({"exit": code, "findings": []}), stderr="diagnostic"
    )
    setup.recorder.side_effect = error
    assert invoke(setup) == 2
    assert "tool-check: REFUSED: the check could not run: " in capsys.readouterr().out


def test_key_failure_cannot_run(setup, capsys):
    setup.cctao.return_value = SimpleNamespace(returncode=4, stdout=json.dumps({"exit": 4, "findings": []}), stderr="")
    setup.key.side_effect = OSError("land/wo unreadable")
    assert invoke(setup) == 2
    setup.recorder.assert_not_called()
    lines = capsys.readouterr().out.splitlines()
    assert lines[-1].startswith("tool-check: REFUSED: the check could not run: ")
    assert "land/wo unreadable" in lines[-1]


@pytest.mark.parametrize(
    "failure",
    [SimpleNamespace(returncode=1, stdout="", stderr="bad git"), OSError("no git")],
    ids=["nonzero", "oserror"],
)
def test_git_failure_cannot_run(setup, capsys, failure):
    if isinstance(failure, Exception):
        setup.git.side_effect = failure
    else:
        setup.git.return_value = failure
    assert invoke(setup) == 2
    setup.cctao.assert_not_called()
    setup.recorder.assert_not_called()
    assert capsys.readouterr().out.splitlines()[-1].startswith("tool-check: REFUSED: the check could not run: ")


def test_cctao_runtime_error_cannot_run(setup, capsys):
    setup.cctao.side_effect = RuntimeError("cctao missing")
    assert invoke(setup) == 2
    setup.recorder.assert_not_called()
    assert "cctao missing" in capsys.readouterr().out


@pytest.mark.parametrize(
    "missing_rules,missing_root,code,stdout,exit_code,expected,cctao_called,lfs,git_lfs",
    [
        pytest.param(
            False,
            False,
            2,
            "error: rules file not found",
            2,
            [
                "  error: rules file not found",
                "tool-check: REFUSED: the check could not run: cctao exited 2",
            ],
            True,
            False,
            "/opt/homebrew/bin/git-lfs",
            id="cctao-stdout-reason",
        ),
        pytest.param(
            True,
            False,
            0,
            '{"exit":0,"findings":[]}',
            2,
            [
                "tool-check: REFUSED: the check could not run: tao.toml missing at the repository top",
            ],
            False,
            False,
            "/opt/homebrew/bin/git-lfs",
            id="missing-rules",
        ),
        pytest.param(
            False,
            True,
            0,
            '{"exit":0,"findings":[]}',
            0,
            [
                "tool-check: {top} lacks .gitignore that the repo has",
                "tool-check: clean",
            ],
            True,
            False,
            "/opt/homebrew/bin/git-lfs",
            id="missing-root-file",
        ),
        pytest.param(
            True,
            True,
            0,
            '{"exit":0,"findings":[]}',
            2,
            [
                "tool-check: {top} lacks .gitignore that the repo has",
                "tool-check: REFUSED: the check could not run: tao.toml missing at the repository top",
            ],
            False,
            False,
            "/opt/homebrew/bin/git-lfs",
            id="missing-rules-and-root",
        ),
        pytest.param(
            False,
            False,
            0,
            '{"exit":0,"findings":[]}',
            2,
            [
                "tool-check: REFUSED: the check could not run: git-lfs not on PATH",
            ],
            False,
            "lfs",
            None,
            id="lfs-git-lfs-missing",
        ),
        pytest.param(
            False,
            False,
            0,
            '{"exit":0,"findings":[]}',
            0,
            ["tool-check: clean"],
            True,
            "lfs",
            "/opt/homebrew/bin/git-lfs",
            id="lfs-git-lfs-on-path",
        ),
        pytest.param(
            False,
            False,
            0,
            '{"exit":0,"findings":[]}',
            0,
            ["tool-check: clean"],
            True,
            "unspecified",
            None,
            id="no-lfs-git-lfs-missing",
        ),
    ],
)
def test_could_not_run_says_why(
    ports,
    setup,
    capsys,
    missing_rules,
    missing_root,
    code,
    stdout,
    exit_code,
    expected,
    cctao_called,
    lfs,
    git_lfs,
):
    ports.which.return_value = git_lfs
    if lfs:
        setup.git.side_effect = lambda argv: SimpleNamespace(
            returncode=0,
            stdout=(
                ("app/a.py\0" if lfs == "lfs" else "")
                if argv == ["git", "ls-files", "-z", ":(attr:filter=lfs)"]
                else str(setup.top) + "\n"
            ),
            stderr="",
        )
    if missing_rules:
        ports.files.remove(setup.top / "tao.toml")
    if missing_root:
        ports.files.write_text((setup.team.repo / ".gitignore"), "*.pyc\n")
        setup.team.c = lambda key, default: [".gitignore"] if key == "root_files" else default
    setup.cctao.return_value = SimpleNamespace(returncode=code, stdout=stdout, stderr="")
    assert invoke(setup) == exit_code
    lines = capsys.readouterr().out.splitlines()
    assert lines == [line.replace("{top}", str(setup.top)) for line in expected]
    if cctao_called:
        setup.cctao.assert_called_once()
    else:
        setup.cctao.assert_not_called()
    if lfs == "lfs" and git_lfs is None:
        assert setup.tool_check_recorder.call_args.args[5] == 2


@pytest.mark.parametrize("stdout,stderr,retry,mode,crates", [
    pytest.param('error: could not compile `cjin-discovery` (test "gone_tests_tests") due to 2 previous errors',
                 "", False, "compare", ["cjin-discovery"], id="crate-stdout"),
    pytest.param("", 'error: could not compile `cjin-discovery` (test "gone_tests_tests") due to 2 previous errors',
                 False, "compare", ["cjin-discovery"], id="crate-stderr"),
    pytest.param("", "error: could not compile `a-crate`\nerror: could not compile `b-crate`\n"
                     "error: could not compile `a-crate`", False, "compare", ["a-crate", "b-crate"],
                 id="multiple-crates"),
    pytest.param("", "engine failed", False, "compare", [], id="no-crate"),
    pytest.param("", "error: could not compile `store`", True, "own-tree: base did not build", ["store"],
                 id="own-tree-crate"),
])
def test_tool_check_did_not_build(setup, monkeypatch, tmp_path, capsys, stdout, stderr, retry, mode, crates):
    team = RequestTeam(setup.ports, tmp_path)
    team.save_wo({"wo": "w", "tree": str(setup.top)})
    setup.team = team
    setup.args.wo = "w"
    setup.args.paths = []
    setup.ports.file_lock = lambda path: nullcontext()
    setup.ports.git = Mock(return_value=SimpleNamespace(returncode=0, stdout="T1", stderr=""))
    setup.ports.now = lambda: "now"
    monkeypatch.setattr(subject, "record_tool_check", checks_record.record_tool_check)
    setup.git.side_effect = lambda args: SimpleNamespace(
        returncode=0, stdout=str(setup.top) if "--show-toplevel" in args else "", stderr="")
    failed = SimpleNamespace(returncode=5, stdout=json.dumps({"exit": 5, "next": "inspect", "output": stdout}),
                             stderr=stderr)
    if retry:
        base_failed = SimpleNamespace(returncode=5, stderr="", stdout=json.dumps({
            "exit": 5, "next": "see the engine output above; --added-lines checks the change without running the base"}))
        setup.cctao.side_effect = [base_failed, failed]
    else:
        setup.cctao.return_value = failed
    assert invoke(setup) == 5
    line = capsys.readouterr().out.splitlines()[-1]
    prefix = "tool-check: REFUSED: the check could not run: cctao exited 5"
    assert line.startswith(prefix)
    if crates:
        assert f"did not build: {crates[0]}" in line
        assert all(crate in line for crate in crates)
    else:
        assert line == prefix
    row = json.loads(setup.ports.files.read_text(team.dir / "checks/w.jsonl").splitlines()[-1])
    assert row["exit"] == 5
    assert row["mode"] == mode
    if crates:
        assert row["did_not_build"] == crates
    else:
        assert "did_not_build" not in row


@pytest.mark.parametrize("case,why", [
    pytest.param("head-unreadable", "HEAD unreadable before the check", id="head-unreadable"),
    pytest.param("head-moved", "HEAD moved from old to new during the check", id="head-moved"),
    pytest.param("append-fails", "disk gone", id="append-fails"),
    pytest.param("clean", "", id="clean"),
])
def test_tool_check_records_or_refuses(setup, monkeypatch, tmp_path, capsys, case, why):
    team = RequestTeam(setup.ports, tmp_path)
    team.save_wo({"wo": "w", "tree": str(setup.top)})
    setup.team = team
    setup.args.wo = "w"
    setup.args.paths = []
    setup.ports.file_lock = lambda path: nullcontext()
    heads = ["old", "new" if case == "head-moved" else "old"]

    def git(tree, *args, **kwargs):
        if args == ("rev-parse", "HEAD"):
            head = heads.pop(0) if len(heads) > 1 else heads[0]
            if case == "head-unreadable":
                return SimpleNamespace(returncode=128, stdout="", stderr="bad git")
            return SimpleNamespace(returncode=0, stdout=head, stderr="")
        return SimpleNamespace(returncode=0, stdout="T1", stderr="")

    setup.ports.git = Mock(side_effect=git)
    setup.ports.now = lambda: "now"
    monkeypatch.setattr(subject, "record_tool_check", checks_record.record_tool_check)
    if case == "append-fails":
        monkeypatch.setattr(checks_record, "append_tool_check", Mock(side_effect=OSError("disk gone")))
    setup.git.side_effect = lambda args: SimpleNamespace(
        returncode=0, stdout=str(setup.top) if "--show-toplevel" in args else "", stderr="")
    record = team.dir / "checks/w.jsonl"
    output = setup.ports.output
    clean_seen = []

    def output_after_record(line):
        if line == "tool-check: clean":
            assert setup.ports.files.exists(record)
            assert json.loads(setup.ports.files.read_text(record).splitlines()[-1])["exit"] == 0
            clean_seen.append(line)
        output(line)

    if case == "clean":
        setup.ports.output = output_after_record
    assert invoke(setup) == (0 if case == "clean" else 2)
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    if case == "clean":
        assert clean_seen == ["tool-check: clean"]
        assert lines[-1] == "tool-check: clean"
    else:
        assert not setup.ports.files.exists(record)
        assert not any(line.startswith(("tool-check: clean", "tool-check: passes ")) for line in lines)
        assert lines[-1].startswith("tool-check: REFUSED: the check could not run: result not recorded: " + why)


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_output_tail_is_limited_to_last_twelve_lines(setup, capsys, stream):
    output = "\n".join(f"line-{i}" for i in range(15))
    setup.cctao.return_value = SimpleNamespace(
        returncode=5, stdout=output if stream == "stdout" else "", stderr=output if stream == "stderr" else ""
    )
    assert invoke(setup) == 5
    lines = capsys.readouterr().out.splitlines()
    assert "  line-2" not in lines
    assert all(f"  line-{i}" in lines for i in range(3, 15))
    assert lines[-1] == "tool-check: REFUSED: the check could not run: cctao exited 5"


def test_exit_six_records_and_prints_uncovered_rules(ports, setup, capsys):
    report = '{"exit":6,"findings":[],"covers_nothing":[{"rule":"empty1","engine":"ruff"},{"rule":"empty2","engine":"ruff"}]}'
    setup.args.wo = "wo-123"
    setup.team.c = lambda key, default: "tools/rules.toml" if key == "check_rules" else default
    ports.files.ensure_folder(setup.top / "tools")
    ports.files.write_text((setup.top / "tools/rules.toml"), "")
    setup.cctao.return_value = SimpleNamespace(returncode=6, stdout=report, stderr="")
    setup.recorder.return_value = ["W#1", "W#2"]

    def key_before_recording(team, top, wo):
        setup.recorder.assert_not_called()
        return "W"

    setup.key.side_effect = key_before_recording

    assert invoke(setup) == 0
    assert capsys.readouterr().out.splitlines() == [
        "tools/rules.toml Reason: empty1 covers nothing (rule-file)",
        "tools/rules.toml Reason: empty2 covers nothing (rule-file)",
        "tool-check: passes with rules that cover nothing (recorded: W#1, W#2)",
    ]
    setup.key.assert_called_once_with(setup.team, setup.top, "wo-123")
    (team, recorded, key), kwargs = setup.recorder.call_args
    assert (team, json.loads(recorded), key, kwargs) == (
        setup.team,
        json.loads(report),
        "W",
        {"rules": "tools/rules.toml"},
    )


@pytest.mark.parametrize(
    "report, ids, expected",
    [
        pytest.param(
            json.dumps(
                {
                    "exit": 6,
                    "findings": [
                        {
                            "severity": "error",
                            "path": "app/a.py",
                            "line": None,
                            "rule": "s1",
                            "what": "leak",
                            "kind": "security",
                        },
                    ],
                    "covers_nothing": [{"rule": "empty", "engine": "ruff"}],
                }
            ),
            ["W#1", "W#2"],
            [
                "app/a.py Reason: s1 leak (security)",
                "tao.toml Reason: empty covers nothing (rule-file)",
                "tool-check: passes with rules that cover nothing (recorded: W#1, W#2)",
            ],
            id="security",
        ),
        pytest.param(
            '{"exit":6,"findings":[{"severity":"warning","path":"app/w.py","line":4,"rule":"w1","what":"warn","kind":"quality"}],"covers_nothing":[{"rule":"empty"}]}',
            ["W#1"],
            [
                "tao.toml Reason: empty covers nothing (rule-file)",
                "tool-check: passes with rules that cover nothing (recorded: W#1)",
            ],
            id="warning",
        ),
        pytest.param(
            '{"exit":6,"findings":[],"covers_nothing":[{"rule":"empty"}]}',
            [],
            [
                "tao.toml Reason: empty covers nothing (rule-file)",
                "tool-check: passes with rules that cover nothing (recorded: none new)",
            ],
            id="no-new-ids",
        ),
    ],
)
def test_exit_six_records_and_prints(setup, capsys, report, ids, expected):
    setup.cctao.return_value = SimpleNamespace(returncode=6, stdout=report, stderr="")
    setup.recorder.return_value = ids
    assert invoke(setup) == 0
    assert capsys.readouterr().out.splitlines() == expected
    setup.recorder.assert_called_once_with(setup.team, report, "W", rules="tao.toml")


@pytest.mark.parametrize(
    "code, report, exit_code, lines",
    [
        pytest.param(
            1,
            json.dumps(
                {
                    "exit": 1,
                    "findings": [
                        {
                            "severity": "error",
                            "path": "app/a.py",
                            "line": 7,
                            "rule": "q1",
                            "what": "bad",
                            "kind": "quality",
                        },
                        {"severity": "warning", "path": "x", "line": 2, "rule": "w", "what": "warn", "kind": "quality"},
                        {
                            "severity": "error",
                            "path": "app/b.py",
                            "line": 9,
                            "rule": "s1",
                            "what": "leak",
                            "kind": "security",
                        },
                    ],
                }
            ),
            0,
            [
                "app/a.py:7 Reason: q1 bad (quality)",
                "app/b.py:9 Reason: s1 leak (security)",
                "tool-check: passes; rule findings warn (recorded: W#1)",
            ],
            id="report-order-errors-only",
        ),
        pytest.param(
            1,
            '{"exit":1,"findings":[{"severity":"error","path":"app/a.py","line":7,"rule":"tm-change-adds-comment-python","what":"bad","kind":"quality"}]}',
            0,
            [
                "app/a.py:7 Reason: tm-change-adds-comment-python bad (quality)",
                "tool-check: passes; rule findings warn (recorded: W#1)",
            ],
            id="form-only",
        ),
        pytest.param(
            1,
            '{"exit":1,"findings":[{"severity":"error","path":"app/a.py","line":7,"rule":"tm-change-adds-comment-python","what":"bad","kind":"quality"},{"severity":"error","path":"app/b.py","line":9,"rule":"r","what":"bad","kind":"quality"}]}',
            0,
            [
                "app/a.py:7 Reason: tm-change-adds-comment-python bad (quality)",
                "app/b.py:9 Reason: r bad (quality)",
                "tool-check: passes; rule findings warn (recorded: W#1)",
            ],
            id="form-plus-code",
        ),
        pytest.param(
            1,
            '{"exit":1,"findings":[{"severity":"error","path":"app/a.py","line":null,"rule":"q1","what":"bad","kind":"quality"}]}',
            0,
            [
                "app/a.py Reason: q1 bad (quality)",
                "tool-check: passes; rule findings warn (recorded: W#1)",
            ],
            id="quality-null-line",
        ),
        pytest.param(
            1,
            '{"exit":1,"findings":[{"severity":"error","path":"app/a.py","line":7,"rule":"q1","what":"bad","kind":"quality"}],"covers_nothing":[{"rule":"empty"}]}',
            0,
            [
                "app/a.py:7 Reason: q1 bad (quality)",
                "tao.toml Reason: empty covers nothing (rule-file)",
                "tool-check: passes; rule findings warn (recorded: W#1)",
            ],
            id="quality-uncovered",
        ),
        pytest.param(
            4,
            '{"exit":4,"findings":[{"severity":"error","path":"app/a.py","line":null,"rule":"s1","what":"leak","kind":"security"}],"covers_nothing":[{"rule":"empty"}]}',
            0,
            [
                "app/a.py Reason: s1 leak (security)",
                "tao.toml Reason: empty covers nothing (rule-file)",
                "tool-check: passes with security findings only (recorded: W#1)",
            ],
            id="security-null-line-uncovered",
        ),
    ],
)
def test_tool_check_prints_findings(setup, capsys, code, report, exit_code, lines):
    setup.cctao.return_value = SimpleNamespace(returncode=code, stdout=report, stderr="")
    assert invoke(setup) == exit_code
    assert capsys.readouterr().out.splitlines() == lines


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'missing_root_files')
    isolate(monkeypatch, checks_record, 'git', 'now')
    isolate(monkeypatch, findings_store, 'FindingsLock', 'agree_finding', 'finding_receipt', 'load_findings', 'now', 'require_v55', 'save_findings')
