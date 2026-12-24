# codechi:test zit
"""The process invocation, GROUP environment and scope of a scoped check, could-not-run values, and checker
identity's candidate words."""

import pytest
from dan.model.errors import CouldNotRunRefusal
from dan.paths.env_name import env_name
from dan.zone.check_could_not_run import CHECK_COULD_NOT_RUN
from dan.zone.checker_identity import _words
from dan.zone.run_check import run_check


@pytest.mark.parametrize("text, includes, excludes", [
    pytest.param("case x in (a) cmd_a;; esac", ["cmd_a"], [], id="case-pattern"),
    pytest.param("f() { cmd_fn; }", ["cmd_fn"], [], id="function-body"),
    pytest.param("echo $(a)>f; case x in b) cmd_b;; esac", ["a", "cmd_b"], ["f"], id="subst-then-case"),
    pytest.param("x=${a#b} cmd_after", ["cmd_after"], [], id="hash-in-word"),
    pytest.param("p >out 2>err &>both >>app >|clob 2>&1 cmd_z", ["cmd_z"],
                 ["out", "err", "both", "app", "clob"], id="redirect-targets"),
    pytest.param("tee >(cmd_ps) <in", ["cmd_ps", "in"], [], id="process-subst"),
    pytest.param("CC=bin/cc make", ["bin/cc", "make"], [], id="assignment-value"),
    pytest.param("a \\\nb", ["a", "b"], [], id="continuation"),
    pytest.param("# note \\\ncmd_real", ["cmd_real"], [], id="comment-ends-at-newline"),
    pytest.param("cmd\\\\\ncmd_real", ["cmd_real"], [], id="escaped-backslash-then-newline"),
    pytest.param("a\\\n#x ; cmd_real", ["cmd_real"], [], id="hash-after-continuation"),
    pytest.param("for f in a; do cmd_do; done", ["cmd_do"], [], id="for-do"),
    pytest.param("if cmd_if; then cmd_then; fi", ["cmd_if", "cmd_then"], [], id="if-then"),
    pytest.param("! cmd_neg", ["cmd_neg"], [], id="bang"),
    pytest.param("time cmd_time", ["cmd_time"], [], id="time"),
    pytest.param("python3 bin/tool.py", ["python3", "bin/tool.py"], [], id="interpreted-script"),
    pytest.param("# don't\nmake&&cmd_y", ["cmd_y"], [], id="quote-in-comment"),
    pytest.param("# don't\nmake&&cmd_y\n# it's", ["make", "cmd_y"], [], id="quotes-across-comments"),
    pytest.param("# don't\nmake \\\ncmd_z", ["make", "cmd_z"], [], id="continuation-after-comment"),
    pytest.param("./bin/cmd\\\n-check.sh", ["./bin/cmd-check.sh"], ["./bin/cmd"], id="continuation-inside-word"),
    pytest.param('echo "x\ny" ; cmd_real "z\nw"', ["cmd_real"], [], id="multi-line-quote"),
    pytest.param('echo "a\n# b" ; cmd_real', ["cmd_real"], [], id="hash-in-open-quote"),
    pytest.param('echo "a # b" cmd_q', ["cmd_q"], [], id="hash-in-quote"),
])
def test_words(text, includes, excludes):
    words = _words(text)
    assert all(word in words for word in includes)
    assert all(word not in words for word in excludes)


@pytest.mark.parametrize("holds", [
    pytest.param(lambda: not CHECK_COULD_NOT_RUN, id="sentinel-falsy"),
    pytest.param(lambda: CHECK_COULD_NOT_RUN is not False and CHECK_COULD_NOT_RUN is not None, id="sentinel-distinct"),
    pytest.param(lambda: isinstance(CouldNotRunRefusal("x"), str) and CouldNotRunRefusal("x") == "x",
                 id="refusal-is-its-text"),
])
def test_could_not_run_values(holds):
    assert holds()


@pytest.mark.parametrize("all_groups,group,test_group,expected_group,scope,blind", [
    pytest.param(False, None, "unit", "unit", "pk/A", None, id="default"),
    pytest.param(True, "unit", "integration", None, "pk/A group=all", None, id="all-groups"),
    pytest.param(True, "unit", "integration", None, "pk/A", "1", id="blind-all-groups"),
    pytest.param(False, None, "integration", "integration", "pk/A", "1", id="blind-integration"),
    pytest.param(True, "unit", "integration", None, "pk/A group=all", "yes", id="non-one-all-groups"),
])
def test_run_check_invokes_only_the_check_without_timeout(zone_ports, tmp_path, monkeypatch, all_groups, group, test_group,
                                                        expected_group, scope, blind):
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        from dan.model.process import Result
        return Result(0)

    zone_ports.files.ensure_folder(tmp_path / ".git")
    monkeypatch.setattr(zone_ports.proc, "run", run)
    zone_ports.which = lambda name, path=None: "/tools/codeteam-slot" if name == "codeteam-slot" else None
    zone_ports.env["ZONE_CHECK_CMD"] = "printf ok"
    if blind is None:
        zone_ports.env.pop("ZONE_CHECK_GROUP_BLIND", None)
    else:
        zone_ports.env["ZONE_CHECK_GROUP_BLIND"] = blind
    zone_ports.env.pop("ZONE_CHECK", None)
    zone_ports.env[env_name("CODETEAM_TEST_GROUP")] = test_group
    zone_ports.env.pop("GROUP", None)
    if group is not None:
        zone_ports.env["GROUP"] = group
    guards = {}
    kwargs = {"all_groups": True} if all_groups else {}
    run_check(tmp_path, "pk/A", "tree", guards, **kwargs, ports=zone_ports)
    assert [argv for argv, _ in calls if argv[0] != "git"] == [
        ["/tools/codeteam-slot", "--always", "--", "sh", "-c", 'printf ok "$@"', "zone-check", "pk/A"]
    ]
    check_env = next(kwargs["env"] for argv, kwargs in calls if argv[0] == "/tools/codeteam-slot")
    assert check_env.get("GROUP") == expected_group
    assert set(guards["checks"]) == {scope}
    assert all("clean" not in str(arg) for argv, _ in calls for arg in argv)
    assert all("timeout" not in kwargs for _, kwargs in calls)
