# codechi:test zut
import time
from pathlib import Path
from unittest.mock import Mock

import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.mode_start import mode_start
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("zone,source", [
    pytest.param("hooks", "startup", id="active-start"),
    pytest.param("hooks", "compact", id="active-compact"),
    pytest.param(".", "compact", id="inactive-compact"),
])
@pytest.mark.parametrize("present,selected", [
    pytest.param(("canonical", "legacy"), "canonical", id="both"),
    pytest.param(("canonical",), "canonical", id="canonical-only"),
    pytest.param(("legacy",), "legacy", id="legacy-only"),
    pytest.param((), None, id="neither"),
])
def test_mode_start_handoff_brief(monkeypatch, zone, source, present, selected):
    ctx = Session(**hook_inputs({
        "CODETEAM_ZONE": zone,
        "CODETEAM_SWT": "/team/workcrews/hooks/tree",
        "CODETEAM_SESSION": "hooks",
    }))
    files = ctx.ports.files
    paths = {
        "canonical": ctx.LANE_DIR / "ledger/reports/handoff.md",
        "legacy": ctx.LANE_DIR / "ledger/handoff.md",
    }
    mtimes = {"canonical": 1700000000, "legacy": 1600000000}
    for name in present:
        files.ensure_folder(paths[name].parent)
        files.write_text(paths[name], f"{name} handoff")
        files.set_times(paths[name], (mtimes[name], mtimes[name]))
    before = {name: (files.read_bytes(paths[name]), files.info(paths[name])) for name in present}
    mutations = {}
    for method in ("write", "write_text", "write_atomic", "append", "touch", "remove", "remove_tree",
                   "move_atomic", "copy_metadata_and_bytes", "hardlink", "set_times", "set_times_ns",
                   "chmod", "symlink", "create_exclusive"):
        mutations[method] = Mock(wraps=getattr(files, method))
        monkeypatch.setattr(files, method, mutations[method])

    mode_start(ctx, {"source": source, "session_id": "session-1"})

    for method, calls in mutations.items():
        for call in calls.call_args_list:
            paths_used = call.args[:2] if method in ("move_atomic", "copy_metadata_and_bytes", "hardlink") else call.args[:1]
            assert not any(Path(path) in paths.values() for path in paths_used)
    for name, path in paths.items():
        assert files.exists(path) == (name in present)
        if name in present:
            assert (files.read_bytes(path), files.info(path)) == before[name]
    output = ctx.stdout.getvalue()
    for name, path in paths.items():
        assert (str(path) in output) == (name == selected)
    if zone == "hooks" and selected:
        timestamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(mtimes[selected]))
        assert timestamp in output
    if source == "compact":
        assert ".claude/commands/recover-from-compact.md" in output
