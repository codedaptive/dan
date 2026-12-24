# codechi:test zit
"""Repeated builds outside request folders retain Cargo incremental settings."""
from dan.buildq.slot.client import command
from dan.testing.buildq import held_slot


def test_offline_rebuild(ports, tmp_path):
    tool = tmp_path / "tools/cargo"
    ports.files.ensure_folder(tool.parent)
    ports.files.write_text(tool, "executable", mode=0o755)
    held_slot(ports, tmp_path / "queue")
    ports.env.update(PATH=str(tool.parent), CODETEAM_SLOT_HELD="1", CARGO_NET_OFFLINE="true",
                     CARGO_TARGET_DIR=str(tmp_path / "target"), RUSTC_WRAPPER="")
    for _ in range(2):
        assert command(ports, "cargo", ["build", "--workspace"]) == [str(tool), "build", "--workspace"]
        assert ports.env["RUSTC_WRAPPER"] == ""
        assert ports.env["CARGO_TARGET_DIR"] == str(tmp_path / "target")
        assert "CARGO_INCREMENTAL" not in ports.env
