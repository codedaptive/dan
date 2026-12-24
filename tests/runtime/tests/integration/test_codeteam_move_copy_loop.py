# codechi:test zit
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest
from dan.model.env_prefix import env_prefix
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES


@pytest.mark.parametrize("case", ["partial-copy", "rerun", "rerun-differs", "remote-old-untouched", "busy"])
def test_codeteam_move_copy_loop(tmp_path, case):
    rerun = case in ("rerun", "rerun-differs")
    hosts = tmp_path / ".local/state/codeteam/hosts.json"
    hosts.parent.mkdir(parents=True)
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
    remote_old = tmp_path / "remotes/source-host/devlop/.codeteam-hosts.json"
    stale_hosts = b'{"teams": {"aimodel": "source"}, "stale": true}\n'
    if case == "remote-old-untouched":
        remote_old.write_bytes(stale_hosts)
    scripts = {
        "rsync": '#!/bin/bash\nprintf "%s\\n" "$*" >> "$HOME/rsync.log"\n',
        "pgrep": '#!/bin/bash\n[ -z "${TEST_PGREP_BUSY:-}" ] || printf "%s\\n" "$TEST_PGREP_BUSY"\n',
        "scp": '''#!/bin/bash
printf "%s\\n" "$*" >> "$HOME/scp.log"
while [ "$1" = "-q" ] || [ "$1" = "-o" ]; do
  if [ "$1" = "-o" ]; then shift 2; else shift; fi
done
target=${2%%:*}
[ "$target" != "${TEST_FAIL_COPY:-}" ] || exit 1
cp "$1" "$HOME/remotes/$target/${2#*:}"
''',
        "ssh": '''#!/bin/bash
while [ "$1" = "-o" ]; do shift 2; done
target=$1
shift
HOME="$HOME/remotes/$target" /bin/bash -c "$*"
''',
    }
    for name, content in scripts.items():
        executable = tools / name
        executable.write_text(content)
        executable.chmod(0o755)
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, env_prefix(), "CT_"))}
    env.update({
        "HOME": str(tmp_path),
        "TMPDIR": str(tmp_path),
        "PATH": f"{tools}:/usr/bin:/bin",
        env_name("CODETEAM_MOVE_NODE"): "fixture-mac",
        env_name("CODETEAM_MOVE_PY"): sys.executable,
        env_name("CODETEAM_MOVE_RSYNC"): str(tools / "rsync"),
    })
    if case in ("partial-copy", "rerun", "rerun-differs"):
        env["TEST_FAIL_COPY"] = "middle-host"
    if case == "busy":
        env["TEST_PGREP_BUSY"] = "4242 /Users/x/devlop/team-aimodel/run/loop"
    script = Path(__file__).resolve().parents[3].parent / "bin/codeteam-move"
    command = ["/bin/bash", str(script), "aimodel"]
    first = subprocess.run(command, cwd=tmp_path, env=env, text=True, capture_output=True,
                           stdin=subprocess.DEVNULL)
    if case == "busy":
        assert first.returncode == 3, first.stdout + first.stderr
        assert "still has processes" in first.stderr
        assert env["TEST_PGREP_BUSY"] in first.stderr
        assert not (tmp_path / "rsync.log").exists()
        assert json.loads(hosts.read_text())["teams"]["aimodel"] == "source"
        return
    assert hosts.is_file(), first.stdout + first.stderr
    assert json.loads(hosts.read_text())["teams"]["aimodel"] == "mac", first.stderr
    if rerun:
        (tmp_path / "rsync.log").write_text("")
        (tmp_path / "scp.log").write_text("")
        env.pop("TEST_FAIL_COPY")
        middle = tmp_path / "remotes/middle-host/.local/state/codeteam/hosts.json"
        if case == "rerun-differs":
            middle.parent.mkdir(parents=True, exist_ok=True)
            middle.write_text('{"machines": {}, "teams": {"aimodel": "source"}}')
        result = subprocess.run(command, cwd=tmp_path, env=env, text=True, capture_output=True,
                                stdin=subprocess.DEVNULL)
        output = result.stdout + result.stderr
    else:
        result = first
        output = result.stdout + result.stderr
    if case == "rerun-differs":
        assert result.returncode == 3, output
        assert "middle-host" in result.stderr
        assert "last-host" not in result.stderr
        assert "source-host" not in result.stderr
        assert "every machine" not in output
        assert middle.read_text() == '{"machines": {}, "teams": {"aimodel": "source"}}'
        assert (tmp_path / "scp.log").read_text() == ""
        assert not list((tmp_path / "remotes").rglob("*.tmp"))
        return
    if rerun:
        assert "already lives here" not in output
        assert result.returncode == 0, output
        assert "every machine" in output
        assert (tmp_path / "rsync.log").read_text() == ""
    if case == "partial-copy":
        targets = ("source-host", "last-host")
    else:
        assert result.returncode == 0, output
        targets = ("source-host", "middle-host", "last-host")
    for target in targets:
        copied = tmp_path / "remotes" / target / ".local/state/codeteam/hosts.json"
        assert copied.is_file(), output
        assert json.loads(copied.read_text())["teams"]["aimodel"] == "mac"
    if case == "remote-old-untouched":
        assert remote_old.is_file() and remote_old.read_bytes() == stale_hosts
    if case == "partial-copy":
        assert result.returncode != 0, output
        assert "middle-host" in output
        assert "scp" in output
        assert "middle-host:.local/state/codeteam/hosts.json.tmp" in output
        assert "ssh middle-host" in output
        assert "mv ~/.local/state/codeteam/hosts.json.tmp ~/.local/state/codeteam/hosts.json" in output
        assert "every machine" not in output
