# codechi:test zit
import plistlib

import pytest
from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.paths.env_name import env_name


@pytest.mark.parametrize("plists,override,rc,stderr,error,argv,tokens", [
    pytest.param([("a.plist", "com.test.a-buildq", "codeteam-buildq", "queue")], False, 0, "", None,
                 ["/bin/launchctl", "kickstart", "gui/501/com.test.a-buildq"], None, id="one-job"),
    pytest.param([("b.plist", "com.test.a", "codeteam-buildq", "queue"),
                  ("a.plist", "com.test.z", "codeteam-buildq", "queue")], False, 0, "", None,
                 ["/bin/launchctl", "kickstart", "gui/501/com.test.z"], None, id="first-file"),
    pytest.param([], False, 0, "", None, None,
                 ["no installed launchd job", env_name("CODETEAM_BUILDQ_LAUNCH")], id="no-plist"),
    pytest.param([("a.plist", "com.test.a", "another-program", "queue")], False, 0, "", None, None,
                 ["no installed launchd job", env_name("CODETEAM_BUILDQ_LAUNCH")], id="another-program"),
    pytest.param([("a.plist", "com.test.a", "codeteam-buildq", "another-queue")], False, 0, "", None, None,
                 ["no installed launchd job", env_name("CODETEAM_BUILDQ_LAUNCH")], id="another-queue"),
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
def test_launch_installed_job(zone_ports, monkeypatch, root, tmp_path, plists, override, rc, stderr, error, argv, tokens):
    zone_ports.root = root
    zone_ports.env = {}
    q, agents = tmp_path / "queue", tmp_path / "agents"
    for filename, label, program, queue in plists:
        zone_ports.files.ensure_folder(agents)
        zone_ports.files.write_atomic(agents / filename, plistlib.dumps({
            "Label": label,
            "ProgramArguments": ["/opt/homebrew/bin/python3", str(root / "bin" / program), "--standby"],
            "EnvironmentVariables": {env_name("CODETEAM_QUEUE_DIR"): str(tmp_path / queue)},
        }))
    if override:
        zone_ports.env[env_name("CODETEAM_BUILDQ_LAUNCH")] = "/x/fake-launchctl"

        def kick(call):
            if error:
                raise ProcessError(str(error))
            return 0, Result(rc, stderr=stderr.encode())

        zone_ports.proc.programs["/x/fake-launchctl"] = kick
    elif rc == 0 and argv:
        label = argv[-1].split("/")[-1]
        plist = agents / "a.plist"
        zone_ports.launchd.plists[plist] = zone_ports.files.read_bytes(plist)
        assert zone_ports.launchd.install(plist).installed
        assert label in zone_ports.launchd.loaded

    from unittest.mock import Mock
    start = Mock(wraps=zone_ports.launchd.start_queue)
    run = Mock(wraps=zone_ports.proc.run)
    monkeypatch.setattr(zone_ports.launchd, "start_queue", start)
    monkeypatch.setattr(zone_ports.proc, "run", run)
    reason = zone_ports.rules.start_runner(zone_ports, q, agents=agents)
    if argv is None:
        assert not start.called and not run.called
        assert str(q) in reason
        assert str(agents) in reason
    elif override:
        assert not start.called
        run.assert_called_once_with(argv, cwd="/", new_session=True,
                                    env={**zone_ports.env, env_name("CODETEAM_QUEUE_DIR"): str(q)})
    else:
        assert not run.called
        start.assert_called_once_with(argv[-1].split("/")[-1], {env_name("CODETEAM_QUEUE_DIR"): str(q)})
    if tokens is None:
        assert reason is None
    else:
        for token in tokens:
            assert token in reason
    if rc == 113 and not override:
        assert f"launchctl bootstrap gui/501 {agents}/com.test.a-buildq.plist" in reason
    if rc == 113 and override:
        assert "launchctl bootstrap" not in reason
