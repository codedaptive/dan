# codechi:test zit
# Chose: zit, the run spawns bash, python3 and stand-in scp/ssh/rsync; tests/runtime/tests/unit/ is the only runtime folder jin.toml lists whole.
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize("rerun", [False, True], ids=["partial-copy", "rerun"])
def test_codeteam_move_copy_loop(tmp_path, rerun):
    hosts = tmp_path / "devlop/.codeteam-hosts.json"
    hosts.parent.mkdir()
    hosts.write_text(json.dumps({
        "machines": {
            "mac": {"local_name": "fixture-mac", "ssh": "mac-host"},
            "source": {"local_name": "fixture-source", "ssh": "source-host"},
            "middle": {"local_name": "fixture-middle", "ssh": "middle-host"},
            "last": {"local_name": "fixture-last", "ssh": "last-host"},
        },
        "teams": {"aimodel": "source"},
    }))
    tools = tmp_path / "bin"
    tools.mkdir()
    for target in ("source-host", "middle-host", "last-host"):
        (tmp_path / "remotes" / target / "devlop").mkdir(parents=True)
    scripts = {
        "rsync": '#!/bin/bash\nprintf "%s\\n" "$*" >> "$HOME/rsync.log"\n',
        "scp": '''#!/bin/bash
while [ "$1" = "-q" ] || [ "$1" = "-o" ]; do
  if [ "$1" = "-o" ]; then shift 2; else shift; fi
done
target=${2%%:*}
[ "$target" != "${TEST_FAIL_COPY:-}" ] || exit 1
cp "$1" "$HOME/remotes/$target/devlop/.codeteam-hosts.json.tmp"
''',
        "ssh": '''#!/bin/bash
while [ "$1" = "-o" ]; do shift 2; done
target=$1
shift
case "$*" in
  mv\\ *) mv "$HOME/remotes/$target/devlop/.codeteam-hosts.json.tmp" "$HOME/remotes/$target/devlop/.codeteam-hosts.json" ;;
esac
''',
    }
    for name, content in scripts.items():
        executable = tools / name
        executable.write_text(content)
        executable.chmod(0o755)
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_"))}
    env.update({
        "HOME": str(tmp_path),
        "TMPDIR": str(tmp_path),
        "PATH": f"{tools}:/usr/bin:/bin",
        "CODETEAM_MOVE_NODE": "fixture-mac",
        "CODETEAM_MOVE_PY": sys.executable,
        "CODETEAM_MOVE_RSYNC": str(tools / "rsync"),
        "TEST_FAIL_COPY": "middle-host",
    })
    script = Path(__file__).resolve().parents[3].parent / "bin/codeteam-move"
    command = ["/bin/bash", str(script), "aimodel"]
    first = subprocess.run(command, cwd=tmp_path, env=env, text=True, capture_output=True,
                           stdin=subprocess.DEVNULL)
    if rerun:
        assert json.loads(hosts.read_text())["teams"]["aimodel"] == "mac", first.stderr
        (tmp_path / "rsync.log").write_text("")
        env.pop("TEST_FAIL_COPY")
        result = subprocess.run(command, cwd=tmp_path, env=env, text=True, capture_output=True,
                                stdin=subprocess.DEVNULL)
        output = result.stdout + result.stderr
        assert "already lives here" not in output
        assert result.returncode == 0, output
        assert "every machine" in output
        assert (tmp_path / "rsync.log").read_text() == ""
        targets = ("source-host", "middle-host", "last-host")
    else:
        result = first
        output = result.stdout + result.stderr
        targets = ("last-host",)
    for target in targets:
        copied = tmp_path / "remotes" / target / "devlop/.codeteam-hosts.json"
        assert copied.is_file(), output
        assert json.loads(copied.read_text())["teams"]["aimodel"] == "mac"
    if not rerun:
        assert result.returncode != 0, output
        assert "middle-host" in output
        assert "scp" in output
        assert "every machine" not in output
