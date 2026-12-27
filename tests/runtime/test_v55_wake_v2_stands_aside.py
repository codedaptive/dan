# codechi:test zut
from pathlib import Path

import pytest

from dan.model.process import Result


@pytest.mark.parametrize("options", [
    pytest.param([], id="wake"),
    pytest.param(["--plan"], id="plan"),
])
def test_wake_v2_stands_aside(runtime_session, shared_files, capsys, options):
    manifest = Path("/manifests/team.toml")
    shared_files.ensure_folder(manifest.parent)
    shared_files.write_text(manifest, 'product = "dan-team"\nrepo = "/repo"\nbase = "main"\nworktree_root = "/team-root"\n')
    shared_files.ensure_folder(Path("/team-root/team/v2"))
    shared_files.write_text(Path("/team-root/team/v2/up"), "")
    runtime_session.ports.proc.programs[runtime_session.ports.python] = lambda call: (0, Result(0))
    runtime_session.ports.arguments = lambda: ["wake", str(manifest), *options]

    runtime_session.main()

    assert runtime_session.ports.proc.processes == {}
    if options:
        out = capsys.readouterr().out
        assert "com.codeteam.dan.team.minute" in out
        assert "cron" not in out
