"""Program boundaries that cannot be established by a logic fake."""
import ast
import json
import runpy
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


def test_sccache_tmpdir(tmp_path):
    stub = tmp_path / "stub"
    stub.write_text('#!/bin/sh\nprintf "%s" "$TMPDIR"\n')
    stub.chmod(0o700)
    script = ROOT / "bin/sccache-wt/sccache"
    for shell, executable, incremental in [([], str(stub), False), ([], "~/stub", False),
                                           (["/bin/dash"], "~/stub", False), ([], str(stub), True)]:
        args = [str(stub), "-C", "incremental=/x"] if incremental else ["--help"]
        caller = tmp_path / "caller"
        result = subprocess.run([*shell, script, *args], capture_output=True, text=True, check=True,
                                env=dict(PATH="/usr/bin:/bin", HOME=str(tmp_path), TMPDIR=str(caller),
                                         CODETEAM_SCCACHE_BIN=executable))
        expected = caller if incremental else tmp_path / "Library/Caches/codeteam-sccache-tmp"
        assert result.stdout == str(expected)
        if not incremental:
            assert expected.is_dir()


def test_watchdog_import_uses_own_checkout(tmp_path, monkeypatch, capsys):
    decoy = tmp_path / "lib/dan/adapters"
    decoy.mkdir(parents=True)
    (decoy / "launchd.py").write_text("DECOY=True\n")
    monkeypatch.chdir(tmp_path)
    with patch.dict(sys.modules), patch.object(sys, "path", [str(tmp_path / "lib"), *sys.path]):
        for name in list(sys.modules):
            if name.startswith(("dan.", "buildq.")) or name in ("dan", "buildq", "codeteam_buildq_rules"):
                del sys.modules[name]
        with (patch.object(subprocess, "Popen", side_effect=AssertionError("process during import")),
              patch.object(subprocess, "run", side_effect=AssertionError("command during import")),
              patch.object(Path, "read_text", side_effect=AssertionError("state read during import")),
              patch.object(Path, "write_text", side_effect=AssertionError("state write during import")),
              patch.object(Path, "mkdir", side_effect=AssertionError("mkdir during import"))):
            runpy.run_path(str(ROOT / "bin/codeteam-watchdog"))
        module = sys.modules["dan.adapters.launchd"]
        assert Path(module.__file__).resolve() == ROOT / "lib/dan/adapters/launchd.py"
        assert not hasattr(module, "DECOY")
        assert capsys.readouterr() == ("", "")


def test_slot_system_interpreter(tmp_path):
    script = ROOT / "bin/codeteam-slot"
    ast.parse(script.read_text(), feature_version=(3, 9))
    cargo = tmp_path / "cargo"
    cargo.write_text('#!/bin/sh\necho "$PPID $CODETEAM_SLOT_HELD" > "$HOME/child"\necho ran\nexit 7\n')
    cargo.chmod(0o700)
    (tmp_path / "sitecustomize.py").write_text(
        'import sys, os\n'
        'with open(os.path.join(os.environ["HOME"], "interpreters"), "a") as log:\n'
        '    print(sys.executable, sys.argv[0], file=log)\n')
    result = subprocess.run(["/usr/bin/python3", script, "cargo", "build"], text=True, capture_output=True,
                            env=dict(PATH=f"{tmp_path}:/usr/bin:/bin", HOME=str(tmp_path), PYTHONPATH=str(tmp_path),
                                     CODETEAM_QUEUE_DIR=str(tmp_path / "queue"), CODETEAM_BUILDQ_LAUNCH="/usr/bin/false"))
    assert result.returncode == 7 and result.stdout == "ran\n", result.stderr
    client, child = (tmp_path / "interpreters").read_text().splitlines()
    assert client.endswith(f" {script}")
    assert child == client.removesuffix(str(script)) + str(ROOT / "bin/buildq/slot/run_tool.py")
    job, = (tmp_path / "queue").glob("*.json")
    row = json.loads(job.read_text())
    assert (tmp_path / "child").read_text() == f"{row['pid']} 1\n"
    assert row["state"] == "done" and row["exit"] == 7 and row["fallback"]
    assert job.stat().st_mode & 0o777 == 0o600
    assert job.parent.stat().st_mode & 0o777 == 0o700


def test_install_output_and_status(tmp_path):
    checkout = tmp_path / "tool"
    (checkout / "bin").mkdir(parents=True)
    for name in ("share", "lib", "bin/buildq"):
        (checkout / name).symlink_to(ROOT / name)
    launchctl = tmp_path / "launchctl"
    launchctl.write_text('#!/bin/sh\ncase "$1" in\n'
                         ' print) exit "$VISIBLE" ;;\n'
                         ' bootout) exit 1 ;;\n'
                         ' bootstrap) echo "bootstrap reason" >&2; exit "$BOOTSTRAP" ;;\n'
                         ' *) exit 99 ;;\nesac\n')
    launchctl.chmod(0o700)
    for name in ("codeteam-watchdog", "codeteam-buildq"):
        script = checkout / "bin" / name
        script.write_bytes((ROOT / "bin" / name).read_bytes())
        label = f"com.codeteam.{name}"
        refusal = f"{label} not installed: com.bob.{name} is still loaded after its bootout\n"
        failed = f"{label} not installed: launchctl bootstrap failed: bootstrap reason\n"
        for visible, bootstrap, expected in [
            ("0", "0", (1, "", refusal)),
            ("113", "5", (1, "", failed)),
            ("113", "0", (0, f"installed {label}\n", "")),
        ]:
            result = subprocess.run([sys.executable, script, "install"], capture_output=True, text=True,
                                    env=dict(HOME=str(tmp_path), PATH=str(tmp_path), VISIBLE=visible,
                                             BOOTSTRAP=bootstrap), timeout=15)
            assert (result.returncode, result.stdout, result.stderr) == expected
