# codechi:test zit
import os
import shutil
import subprocess
from pathlib import Path


def test_codeteam_start_uses_install_root(tmp_path):
    root = tmp_path / "pilot-checkout"
    (root / "bin").mkdir(parents=True)
    (root / "v2/bin").mkdir(parents=True)
    shutil.copy2(Path(__file__).resolve().parents[3] / "bin/codeteam-start", root / "bin/codeteam-start")
    calls = tmp_path / "calls"
    for path, name in [(root / "bin/codeteam-land", "codeteam-land"),
                       (root / "v2/bin/codeteam2", "codeteam2")]:
        path.write_text(f'#!/bin/sh\nprintf "%s %s\\n" "{name}" "$*" >> "$CALLS"\n')
        path.chmod(0o755)
    home = tmp_path / "home"
    manifest = home / "devlop/team-sample/team/manifest/sample.toml"
    manifest.parent.mkdir(parents=True)
    manifest.write_text("")
    local_bin = home / ".local/bin"
    local_bin.mkdir(parents=True)
    (local_bin / "codeteam-start").symlink_to(root / "bin/codeteam-start")
    decoy = local_bin / "codeteam2"
    decoy.write_text('#!/bin/sh\necho decoy >> "$CALLS"\n')
    decoy.chmod(0o755)
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    (stubs / "launchctl").write_text("#!/bin/sh\nexit 0\n")
    (stubs / "launchctl").chmod(0o755)
    result = subprocess.run([str(local_bin / "codeteam-start"), "sample"],
                            env=dict(os.environ, HOME=str(home), PATH=f"{stubs}:/usr/bin:/bin", CALLS=str(calls)),
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert calls.read_text().splitlines() == [
        f"codeteam2 unhalt {manifest}",
        f"codeteam-land {manifest} service install",
        f"codeteam2 up --loop-only {manifest}",
    ]
