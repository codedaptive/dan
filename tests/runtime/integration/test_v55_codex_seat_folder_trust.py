# codechi:test zit
import hashlib
import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest


@pytest.mark.parametrize("case", [
    "mixed-seats", "seat-escape", "outside-project", "sibling-project", "extra-key",
    "linked-root-added", "linked-root-existing", "linked-unrelated", "linked-sibling",
    "linked-descendant", "unverified-root", "external-seat",
])
def test_codex_trust_copy_seat_folders(tmp_path, case):
    root = tmp_path / "team-root"
    external = case.startswith("linked-") or case in {"unverified-root", "external-seat"}
    repo = tmp_path / "external-repo" if external else root / "design" / "repo"
    codex_seat = root / "design" / "codex-seat"
    claude_seat = root / "design" / "claude-seat"
    zone = root / "zwt" / "runtime"
    home = tmp_path / "home"
    home.mkdir()
    env = {"HOME": str(home), "CODEX_HOME": str(root / "pilot-codex"),
           "XDG_CONFIG_HOME": str(home / ".config"), "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TERMINAL_PROMPT": "0",
           "PATH": os.environ.get("PATH", "/usr/bin:/bin")}
    for folder in (repo, claude_seat):
        folder.mkdir(parents=True)
    zone_source = tmp_path / "zone-source"
    subprocess.run(["git", "init", str(zone_source)], check=True, capture_output=True, env=env)
    subprocess.run(["git", "-C", str(zone_source), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "--allow-empty", "-m", "initial"], check=True, capture_output=True, env=env)
    zone.parent.mkdir(parents=True)
    subprocess.run(["git", "-C", str(zone_source), "worktree", "add", "--detach", str(zone)],
                   check=True, capture_output=True, env=env)
    (zone / ".claude").mkdir()
    if external:
        subprocess.run(["git", "init", str(repo)], check=True, capture_output=True, env=env)
        subprocess.run(["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                        "commit", "--allow-empty", "-m", "initial"], check=True, capture_output=True, env=env)
        if case != "unverified-root":
            subprocess.run(["git", "-C", str(repo), "worktree", "add", "-b", "seat", str(codex_seat)],
                           check=True, capture_output=True, env=env)
    if not codex_seat.exists():
        codex_seat.mkdir(parents=True)
    (zone / ".claude" / ".gitignore").write_text("*\n")
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "escape").symlink_to(outside, target_is_directory=True)
    manifest = tmp_path / "selected.toml"
    manifest.write_text(
        f'product = "toy"\nrepo = {json.dumps(str(repo))}\nbase = "main"\n'
        f'worktree_root = {json.dumps(str(root))}\n'
        f'orc_harness = "{"claude_code" if external and case != "external-seat" else "codex"}"\n'
        '[[assistants]]\nname = "codex-seat"\nharness = "codex"\n'
        f'home = {json.dumps(str(root / "escape" if case == "seat-escape" else codex_seat))}\n'
        '[[assistants]]\nname = "claude-seat"\nharness = "claude_code"\n'
        f'home = {json.dumps(str(claude_seat))}\n'
        '[[lanes]]\nname = "runtime"\npath = "runtime"\nharness = "codex"\n'
        '[land]\nenabled = true\nv55 = true\n'
    )
    team_data = root / "team" / "team.json"
    team_data.parent.mkdir()
    team_data.write_text(json.dumps({"lanes": {"runtime": {"path": "runtime"}}}))
    pilot = root / "pilot-codex"
    pilot.mkdir()
    config = pilot / "config.toml"
    kept = root / "existing"
    original = ('model_provider = "proxy"\n'
                f'[projects.{json.dumps(str(kept))}]\ntrust_level = "trusted"\n'
                '[hooks.state."ccdan@dan-selected:old"]\ntrusted_hash = "old"\n'
                '[tui]\nenabled = false\n')
    invalid = {
        "outside-project": outside,
        "sibling-project": tmp_path / "team-root-other",
        "linked-unrelated": tmp_path / "unrelated-repo",
        "linked-sibling": tmp_path / "external-repo-other",
        "linked-descendant": repo / "child",
        "unverified-root": repo,
    }
    if case in invalid:
        original += f'[projects.{json.dumps(str(invalid[case]))}]\ntrust_level = "trusted"\n'
    if case == "linked-root-existing":
        original += f'[projects.{json.dumps(str(repo))}]\ntrust_level = "trusted"\n'
    if case == "extra-key":
        original += f'[projects.{json.dumps(str(root / "extra"))}]\ntrust_level = "trusted"\nnote = "keep"\n'
    config.write_text(original)
    hooks = pilot / "plugins/cache/dan-selected/ccdan/0.10.0/hooks/hooks.json"
    hooks.parent.mkdir(parents=True)
    hooks.write_bytes(b"approved hook content")
    profile = tmp_path / "approval.toml"
    profile.write_text('[hooks.state."ccdan@dan-selected:hooks/hooks.json:stop:0:0"]\n'
                       'trusted_hash = "approved"\n[tui]\nenabled = true\n')
    install = tmp_path / "install.toml"
    install_original = '[codex]\nhooks_sha256 = "old"\n'
    install.write_text(install_original)
    result = subprocess.run(
        [sys.executable, str(Path(__file__).resolve().parents[3] / "bin/ccdan"),
         "codex-trust-copy", str(manifest), str(profile), "--install-path", str(install)],
        cwd=tmp_path, capture_output=True, text=True, env=env,
    )
    assert list(home.iterdir()) == []
    if case in invalid or case in {"seat-escape", "extra-key", "external-seat"}:
        offending = invalid.get(case, {"seat-escape": root / "escape", "extra-key": "note",
                                       "external-seat": repo}.get(case))
        assert result.returncode != 0
        assert str(offending) in result.stderr
        assert config.read_text() == original
        assert install.read_text() == install_original
        assert hooks.read_bytes() == b"approved hook content"
        return
    assert result.returncode == 0, result.stderr
    actual = tomllib.loads(config.read_text())
    assert actual == {
        "model_provider": "proxy",
        "projects": {
            str(kept): {"trust_level": "trusted"},
            str(repo): {"trust_level": "trusted"},
            str(codex_seat): {"trust_level": "trusted"},
            str(zone): {"trust_level": "trusted"},
        },
        "hooks": {"state": {"ccdan@dan-selected:hooks/hooks.json:stop:0:0": {"trusted_hash": "approved"}}},
        "tui": {"enabled": True},
    }
    assert tomllib.loads(install.read_text())["codex"]["hooks_sha256"] == hashlib.sha256(
        b"approved hook content").hexdigest()
