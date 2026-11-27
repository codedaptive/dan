import plistlib

import pytest

import zone_tool.start_runner


@pytest.mark.parametrize("plists,override,rc,stderr,error,argv,tokens", [
    pytest.param([("a.plist", "com.test.a-buildq", "codeteam-buildq", "queue")], False, 0, "", None,
                 ["/bin/launchctl", "kickstart", "gui/501/com.test.a-buildq"], None, id="one-job"),
    pytest.param([("b.plist", "com.test.a", "codeteam-buildq", "queue"),
                  ("a.plist", "com.test.z", "codeteam-buildq", "queue")], False, 0, "", None,
                 ["/bin/launchctl", "kickstart", "gui/501/com.test.z"], None, id="first-file"),
    pytest.param([], False, 0, "", None, None,
                 ["no installed launchd job", "CODETEAM_BUILDQ_LAUNCH"], id="no-plist"),
    pytest.param([("a.plist", "com.test.a", "another-program", "queue")], False, 0, "", None, None,
                 ["no installed launchd job", "CODETEAM_BUILDQ_LAUNCH"], id="another-program"),
    pytest.param([("a.plist", "com.test.a", "codeteam-buildq", "another-queue")], False, 0, "", None, None,
                 ["no installed launchd job", "CODETEAM_BUILDQ_LAUNCH"], id="another-queue"),
    pytest.param([("a.plist", "com.test.a-buildq", "codeteam-buildq", "queue")], False, 113,
                 'Could not find service "com.test.a-buildq" in domain for user gui: 501', None,
                 ["/bin/launchctl", "kickstart", "gui/501/com.test.a-buildq"], ["com.test.a-buildq"],
                 id="not-loaded"),
    pytest.param([], True, 0, "", None, ["/x/fake-launchctl", "kickstart"], None, id="override-no-plist"),
    pytest.param([], True, 113, "Could not find service", None, ["/x/fake-launchctl", "kickstart"],
                 ["exited 113"], id="override-missing-service"),
    pytest.param([], True, 1, "Operation not permitted", None, ["/x/fake-launchctl", "kickstart"],
                 ["exited 1", "Operation not permitted"], id="override-other-failure"),
    pytest.param([], True, 0, "", OSError("boom"), ["/x/fake-launchctl", "kickstart"], ["boom"],
                 id="override-oserror"),
    pytest.param([("a.plist", "com.test.a-buildq", "codeteam-buildq", "queue")], True, 0, "", None,
                 ["/x/fake-launchctl", "kickstart", "gui/501/com.test.a-buildq"], None,
                 id="override-with-plist"),
])
def test_launch_installed_job(launch, monkeypatch, root, tmp_path, plists, override, rc, stderr, error, argv, tokens):
    q, agents = tmp_path / "queue", tmp_path / "agents"
    for filename, label, program, queue in plists:
        agents.mkdir(parents=True, exist_ok=True)
        with (agents / filename).open("wb") as f:
            plistlib.dump({"Label": label,
                           "ProgramArguments": ["/opt/homebrew/bin/python3", str(root / "bin" / program), "--standby"],
                           "EnvironmentVariables": {"CODETEAM_QUEUE_DIR": str(tmp_path / queue)}}, f)
    if override:
        monkeypatch.setenv("CODETEAM_BUILDQ_LAUNCH", "/x/fake-launchctl")
    launch.rc, launch.stderr, launch.error = rc, stderr, error
    reason = zone_tool.start_runner.start_runner(q, agents=agents)
    if argv is None:
        assert launch.calls == []
        assert str(q) in reason
        assert str(agents) in reason
    else:
        assert len(launch.calls) == 1
        args, kwargs = launch.calls[0]
        assert args == argv
        assert kwargs["env"]["CODETEAM_QUEUE_DIR"] == str(q)
        assert kwargs["env"]["CODETEAM_BUILDQ_LOG"] == str(q.parent / "buildq.log")
        assert kwargs["cwd"] == "/"
    if tokens is None:
        assert reason is None
    else:
        for token in tokens:
            assert token in reason
    if rc == 113 and not override:
        assert f"launchctl bootstrap gui/501 {agents}/com.test.a-buildq.plist" in reason
    if rc == 113 and override:
        assert "launchctl bootstrap" not in reason
