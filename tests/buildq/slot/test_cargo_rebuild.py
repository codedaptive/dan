# codechi:test zit
"""Repeated builds outside request folders retain Cargo incremental settings."""
from dan.buildq.slot.client import command
from dan.buildq.slot.ticket_env import TicketEnv
from dan.testing.buildq import child


def test_offline_rebuild(ports, world, tmp_path):
    tool = tmp_path / "tools/cargo"
    ports.files.ensure_folder(tool.parent)
    ports.files.write_text(tool, "executable", mode=0o755)
    holder = child(ports.proc, 0, 60)
    ports.pid = child(ports.proc, 0, 60)
    ports.proc.processes[ports.pid].parent = holder
    world.put("parent", kind="slot", state="running", pid=holder)
    ports.env.update({"PATH": str(tool.parent), TicketEnv.HELD: "1", TicketEnv.TICKET: "parent",
                      "CARGO_NET_OFFLINE": "true", "CARGO_TARGET_DIR": str(tmp_path / "target"), "RUSTC_WRAPPER": ""})
    for _ in range(2):
        assert command(ports, "cargo", ["build", "--workspace"]) == [str(tool), "build", "--workspace"]
        assert ports.env["RUSTC_WRAPPER"] == ""
        assert ports.env["CARGO_TARGET_DIR"] == str(tmp_path / "target")
        assert "CARGO_INCREMENTAL" not in ports.env
