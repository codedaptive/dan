# codechi:test zut
"""Live landing holds protect reused clones by manifest stem."""
import pytest

from dan.buildq.prune import prune_reused_trees


@pytest.mark.parametrize(
    "hold, kind, elsewhere, kept",
    [
        pytest.param("x", "validate", False, True, id="placed-copy-same-stem"),
        pytest.param("y", "validate", False, False, id="other-team"),
        pytest.param("*", "validate", False, True, id="wildcard"),
        pytest.param("elsewhere", "validate", True, True, id="runs-from"),
        pytest.param(None, "validate", False, False, id="no-hold"),
        pytest.param("x", "itest", False, False, id="different-kind"),
    ],
)
def test_prune_reused_trees(tmp_path, cleanup_ports, hold, kind, elsewhere, kept):
    ports = cleanup_ports
    fs = ports.files
    root = tmp_path / "devlop" / "team-x"
    manifest = root / "team" / "manifest" / "x.toml"
    fs.ensure_folder(manifest.parent)
    fs.write(manifest, f'worktree_root = "{root}"\n[land]\n')
    queue = tmp_path / "run" / "queue"
    fs.ensure_folder(queue)
    other = tmp_path / "other"
    if elsewhere:
        fs.ensure_folder(other / "run" / "queue")
    tree = root / "land" / kind
    stale = tree / "target" / "debug" / "incremental" / "old"
    fs.ensure_folder(stale)
    fs.write(stale / "artifact", "old")
    now = 1704067200
    fs.set_times(stale / "artifact", (now - 90000, now - 90000))
    fs.set_times(stale, (now - 90000, now - 90000))
    hold_path = other / "teams" / "z.toml" if hold == "elsewhere" else tmp_path / "teams" / f"{hold}.toml"
    held = set() if hold is None else {("*" if hold == "*" else fs.realpath(hold_path), "validate")}

    lines = prune_reused_trees(
        [manifest], queue, lambda q: set(),
        lambda team: (other, other / "teams" / "z.toml") if elsewhere else None,
        lambda cfg, root: {kind: tree}, lambda stages: held, now=now, ports=ports,
    )

    expected = [] if kept else [f"pruned {tree}: 0 files in 0 old copies, 1 incremental folders, 3 bytes freed"]
    assert lines == expected
    assert fs.exists(stale) is kept


def test_prune_reused_trees_home_queue(tmp_path, cleanup_ports):
    ports = cleanup_ports
    fs = ports.files
    root = tmp_path / "devlop" / "team-x"
    manifest = root / "team" / "manifest" / "x.toml"
    fs.ensure_folder(manifest.parent)
    fs.write(manifest, f'worktree_root = "{root}"\n[land]\n')
    fs.ensure_folder(tmp_path / "run" / "queue")
    tree = root / "land" / "validate"
    stale = tree / "target" / "debug" / "incremental" / "old"
    fs.ensure_folder(stale)
    fs.write(stale / "artifact", "old")
    now = 1704067200
    fs.set_times(stale / "artifact", (now - 90000, now - 90000))
    fs.set_times(stale, (now - 90000, now - 90000))

    lines = prune_reused_trees([manifest], "~/run/queue", lambda q: set(), lambda team: None,
                               lambda cfg, root: {"validate": tree}, lambda stages: set(), now=now, ports=ports)

    assert lines == [f"pruned {tree}: 0 files in 0 old copies, 1 incremental folders, 3 bytes freed"]
