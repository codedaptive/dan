# codechi:test zit
"""The clean targets preserve tracked source and refuse unsafe removals."""

import subprocess

import pytest


@pytest.mark.parametrize("target", ["zone-clean", "clean"])
@pytest.mark.parametrize("case", [
    "tracked", "untracked", "outside-git", "nested", "case-insensitive", "empty-root",
    "upper-tracked", "upper-untracked", "listing-fails", "literal-env", "other-names",
])
def test_clean_tracked_target(tingclean, target, case):
    if case == "outside-git":
        checkout = tingclean.tmp_path / "outside"
        checkout.mkdir()
        probe = subprocess.run(
            ["git", "-C", str(checkout), "rev-parse", "--show-toplevel"],
            env=tingclean.env, capture_output=True, text=True, timeout=20,
        )
        assert probe.returncode != 0
    else:
        (checkout,) = tingclean.checkouts("checkout")

    folder = checkout / ("node_modules" if case == "other-names" else
                         "Target" if case in ("case-insensitive", "upper-tracked", "upper-untracked") else "target")
    folder.mkdir()
    if case in ("case-insensitive", "upper-tracked", "upper-untracked") and not (checkout / "target").exists():
        pytest.skip("requires a case-insensitive filesystem")
    untracked = folder / ("a" if case == "other-names" else "untracked.txt")
    untracked.write_bytes(b"abc" if case == "other-names" else b"build output")
    if case == "other-names":
        other = checkout / "pkg/__pycache__"
        other.mkdir(parents=True)
        (other / "b").write_bytes(b"defg")
    if case in ("tracked", "case-insensitive", "upper-tracked", "literal-env"):
        tracked = folder / "keep.txt"
        tracked.write_text("source", encoding="utf-8")
        subprocess.run(
            ["git", "-C", str(checkout), "add", "-f", f"{folder.name}/keep.txt"],
            env=tingclean.env, check=True, capture_output=True, timeout=20,
        )
        subprocess.run(
            ["git", "-C", str(checkout), "commit", "-qm", "track source"],
            env=tingclean.env, check=True, capture_output=True, timeout=20,
        )
    if case == "case-insensitive":
        folder.rename(checkout / "tmp")
        (checkout / "tmp").rename(checkout / "target")
        folder = checkout / "target"
        tracked = folder / "keep.txt"
        untracked = folder / "untracked.txt"
    if case == "nested":
        nested = checkout / "sub/dir/target"
        nested.mkdir(parents=True)
        (nested / "output").write_bytes(b"1234567")
    if case == "listing-fails":
        (checkout / ".git/index").write_bytes(b"garbage")

    if case == "empty-root":
        decoy = tingclean.home / "target/untracked.txt"
        decoy.parent.mkdir()
        decoy.write_text("home output", encoding="utf-8")
        result = subprocess.run(
            ["make", "-f", str(tingclean.repo / "zone/zone.mk"), target, "ZONE_ROOT="],
            cwd=checkout, env=tingclean.env, capture_output=True, text=True, timeout=20,
        )
    elif case == "literal-env":
        result = subprocess.run(
            ["make", "-f", str(tingclean.repo / "zone/zone.mk"), target], cwd=checkout,
            env={**tingclean.env, "GIT_LITERAL_PATHSPECS": "1"}, capture_output=True, text=True, timeout=20,
        )
    else:
        result = tingclean.make(checkout, target)
    if case == "empty-root":
        assert result.returncode != 0
        assert "zone.mk: ZONE_ROOT is empty; nothing run" in result.stderr
        assert untracked.read_text(encoding="utf-8") == "build output"
        assert decoy.read_text(encoding="utf-8") == "home output"
    elif case in ("outside-git", "listing-fails"):
        assert result.returncode != 0
        if case == "outside-git":
            assert any(line.startswith("clean-build: refused, nothing removed: ") and "not a git repository" in line
                       for line in result.stderr.splitlines())
        else:
            assert "clean-build: refused, nothing removed: git cannot list the tracked files of target" in result.stderr.splitlines()
        assert folder.is_dir()
        assert untracked.read_text(encoding="utf-8") == "build output"
    elif case in ("tracked", "case-insensitive", "upper-tracked", "literal-env"):
        assert result.returncode == 0, result.stderr
        assert folder.is_dir()
        assert tracked.read_text(encoding="utf-8") == "source"
        assert untracked.read_text(encoding="utf-8") == "build output"
        expected = "kept Target: 1 tracked files" if case == "upper-tracked" else "kept target: 1 tracked files"
        assert expected in result.stdout.splitlines()
    else:
        assert result.returncode == 0, result.stderr
        assert not folder.exists()
        if case == "other-names":
            assert not other.exists()
            assert "clean-build: 7 bytes freed" in result.stdout.splitlines()
            again = tingclean.make(checkout, target)
            assert again.returncode == 0, again.stderr
            assert again.stdout.splitlines() == ["clean-build: 0 bytes freed"]
        if case == "nested":
            assert not nested.exists()
            assert "clean-build: 19 bytes freed" in result.stdout.splitlines()
        if case == "upper-untracked":
            assert "clean-build: 12 bytes freed" in result.stdout.splitlines()
