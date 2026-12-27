# codechi:test rit
"""Plugin startup reports failures from autostart teams."""
from dan.model.process import Result
from dan.testing.commands import plugin_inputs


def test_plugin_startup_reports_failed_team(tmp_path):
    from dan.plugin.cmd_startup import cmd_startup

    manifest = tmp_path / "broken.toml"
    cfg = tmp_path / "cfg"
    ports = plugin_inputs(environ={"HERDR_PLUGIN_CONFIG_DIR": str(cfg),
                                   "HERDR_PLUGIN_STATE_DIR": str(tmp_path / "state"),
                                   "HERDR_SOCKET_PATH": str(tmp_path / "sessions/ccdan/herdr.sock")})
    ports.files.ensure_folder(cfg)
    ports.files.write_text(manifest, 'product = "alpha"\n[v2]\nherdr_session = "ccdan"\n')
    ports.files.write_text(cfg / "teams.toml", f'[[team]]\nmanifest = "{manifest}"\nautostart = true\n')

    def up(request):
        assert request.argv[2:] == ("up", str(manifest), "--resume", "--if-was-up")
        data = ports.files.read_manifest(request.argv[3])
        return 0, Result(int(not {"repo", "base"} <= data.keys()))

    ports.proc.programs[ports.python] = up
    assert cmd_startup(ports, None) == 1
    assert len(ports.proc.processes) == 1
