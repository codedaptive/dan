"""Only a child of the same worktree can reuse the parent's Jin 1 run."""
from unittest.mock import Mock

import pytest
from dan.fakes.ccjin import Check
from dan.model.process import Result
from dan.zone.ccjin_json import ccjin_json
from dan.zone.ccjin_nested import RUN_ROOT
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.cmd_test_run import cmd_test


@pytest.mark.parametrize("verb", ["run", "status"])
def test_only_run_marks_its_child(zone_ports, tmp_path, monkeypatch, verb):
    zone_ports.jin.declared["payload"] = Check(("src",), bool)
    zone_ports.jin.files["src/main"] = "changed"
    child = Mock(wraps=zone_ports.jin.answer)
    monkeypatch.setattr(zone_ports.jin, "answer", child)
    ccjin_json(tmp_path, [verb, "payload"], ports=zone_ports)
    assert child.call_args.kwargs["env"].get(RUN_ROOT) == (str(tmp_path) if verb == "run" else None)
    assert RUN_ROOT not in zone_ports.env


@pytest.mark.parametrize("same,ticket", [(True, False), (True, True), (False, False), (False, True)])
def test_submit_bypasses_queue_only_in_parent_folder(zone_ports, tmp_path, patch_zt, same, ticket):
    zone_ports.env[RUN_ROOT] = str(tmp_path if same else tmp_path / "other")
    if ticket:
        zone_ports.env["CODETEAM_BUILDQ_TICKET"] = "parent"
    forwarded = []
    patch_zt("cmd_test", lambda args: forwarded.append(args) or 1)
    patch_zt("whole_set_refused", lambda *args: False)
    patch_zt("widen_request", lambda *args: None)
    patch_zt("jin_version", lambda env: 1)
    patch_zt("ccjin_all_proven", lambda *args: False)
    patch_zt("_guard_refusal", lambda *args: None)
    patch_zt("ensure_runner", lambda *args, **kwargs: None)
    args = ["--single", "--", "make", "check-release-payload"]
    assert cmd_job_submit(args, ports=zone_ports) == (1 if same else 0)
    assert forwarded == ([args] if same else [])
    assert zone_ports.files.exists(zone_ports.queue) is (not same)


@pytest.mark.parametrize("code", [0, 1, 2, 7])
def test_nested_test_runs_command_once_without_reselecting_jin(zone_ports, tmp_path, code):
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_text(manifest, '[land]\nroot_files = ["jin.toml"]')
    zone_ports.env.update({RUN_ROOT: str(tmp_path), "CODETEAM_MANIFEST": str(manifest)})
    zone_ports.proc.programs["make"] = lambda call: (0, Result(code))
    cmd = ["make", "check-release-payload"]
    assert cmd_test(["--single", "--", *cmd], ports=zone_ports) == code
    process, = zone_ports.proc.processes.values()
    assert process.invocation.argv == tuple(cmd) and process.invocation.cwd == str(tmp_path)
    assert not zone_ports.jin.calls


def test_nested_test_one_keeps_marker_for_its_children(zone_ports, tmp_path):
    from dan.zone import cmd_test_one

    manifest = tmp_path / "team.toml"
    zone_ports.files.write_text(manifest, '[land]\nroot_files = ["jin.toml"]')
    zone_ports.env.update({RUN_ROOT: str(tmp_path), "CODETEAM_MANIFEST": str(manifest)})
    zone_ports.files.write_text(tmp_path / "test-pkg.sh", "exit 0")
    zone_ports.proc.programs["bash"] = lambda call: (0, Result(int(call.env.get(RUN_ROOT) != str(tmp_path))))
    assert cmd_test_one.cmd_test_one(["test-pkg.sh"], ports=zone_ports) == 0
    process, = zone_ports.proc.processes.values()
    assert process.invocation.argv == ("bash", "test-pkg.sh")
    assert not zone_ports.jin.calls
