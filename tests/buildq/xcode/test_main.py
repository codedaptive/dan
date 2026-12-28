# codechi:test zit
"""Exercise Xcode's two-stage listing and selection through the process and file ports."""
import json
from pathlib import Path

from dan.buildq.xcode.main import main
from dan.model.process import Result


def test_list_then_run_filtered(ports, tmp_path, capsys, monkeypatch):
    stdin_values = []
    original_run = ports.proc.run

    def record_run(argv, **kwargs):
        if argv[0] == "xcodebuild":
            stdin_values.append(kwargs.get("stdin", b""))
        return original_run(argv, **kwargs)

    monkeypatch.setattr(ports.proc, "run", record_run)
    pkg = tmp_path / "package"
    ports.files.ensure_folder(pkg)
    ports.files.write_atomic(pkg / "Package.swift", "// example")
    ports.git.init(str(pkg))
    ports.env.update(CODETEAM_BUILD_JOBS="3", APP="value", PWD="/skip")
    commands, folders = [], []
    tests = ["Suite/Tests/one()", "Suite/Tests/two()"]

    def manifest(call):
        assert call.cwd == str(pkg)
        assert call.argv[1:] == ("package", "dump-package")
        return 0, Result(0, b'{"name":"App","targets":[{"name":"Suite","type":"test"}]}')

    def xcode(call):
        commands.append(call.argv)
        assert call.cwd == str(pkg)
        assert call.env["TEST_RUNNER_APP"] == "value" and "TEST_RUNNER_PWD" not in call.env
        assert call.argv[call.argv.index("-jobs") + 1] == "3"
        if "-enumerate-tests" in call.argv:
            output = Path(call.argv[call.argv.index("-test-enumeration-output-path") + 1])
            folders.append(output.parent)
            ports.files.write_atomic(output, json.dumps({"values": [{"enabledTests": [
                {"identifier": name} for name in tests]}]}))
        if "-only-testing" in call.argv:
            selected = call.argv[call.argv.index("-only-testing") + 1]
            assert selected.startswith("@") and ports.files.read_text(selected[1:]) == tests[0] + "\n"
            return 0, Result(17)
        return 0, Result(0)

    ports.proc.programs.update(swift=manifest, xcodebuild=xcode)
    argv = ["swift-test-xcode", str(pkg)]
    assert main(ports, [*argv, "--list", "--sanitize=address"]) == 0
    assert capsys.readouterr().out == "\n".join(tests) + "\n"
    assert main(ports, [*argv, "--filter", "Suite.Tests", "--skip=two"]) == 17
    assert len(commands) == 5
    assert stdin_values == [b""] * 5
    assert all(("-enableAddressSanitizer" in cmd) == (i < 2) for i, cmd in enumerate(commands))
    assert len(folders) == 2 and all(not ports.files.exists(folder) for folder in folders)
