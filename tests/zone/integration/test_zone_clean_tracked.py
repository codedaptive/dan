# codechi:test zit
"""The clean targets preserve tracked source and refuse outside a checkout."""

import subprocess

import pytest


@pytest.mark.parametrize("target", ["zone-clean", "clean"])
@pytest.mark.parametrize("case", ["tracked", "untracked", "outside-git"])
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

    folder = checkout / "target"
    folder.mkdir()
    untracked = folder / "untracked.txt"
    untracked.write_text("build output", encoding="utf-8")
    if case == "tracked":
        tracked = folder / "keep.txt"
        tracked.write_text("source", encoding="utf-8")
        subprocess.run(
            ["git", "-C", str(checkout), "add", "-f", "target/keep.txt"],
            env=tingclean.env, check=True, capture_output=True, timeout=20,
        )
        subprocess.run(
            ["git", "-C", str(checkout), "commit", "-qm", "track source"],
            env=tingclean.env, check=True, capture_output=True, timeout=20,
        )

    result = tingclean.make(checkout, target)
    if case == "outside-git":
        assert result.returncode != 0
        assert "refused, nothing removed" in result.stderr
        assert folder.is_dir()
        assert untracked.read_text(encoding="utf-8") == "build output"
    elif case == "tracked":
        assert result.returncode == 0, result.stderr
        assert folder.is_dir()
        assert tracked.read_text(encoding="utf-8") == "source"
        assert untracked.read_text(encoding="utf-8") == "build output"
        assert "kept target: 1 tracked files" in result.stdout
    else:
        assert result.returncode == 0, result.stderr
        assert not folder.exists()
