# codechi:test zit
import pytest
from dan.buildq.slot.client import command


@pytest.mark.parametrize(
    "tree,given,expected",
    [
        ("wo/buildq/order-1", "1", "0"),
        ("wo/buildq/order-1", None, "0"),
        ("zwt/buildq", "1", "1"),
        ("zwt/buildq", "0", "0"),
        ("jj-integration", "1", "1"),
        ("jj-integration", "0", "0"),
    ],
)
def test_slot_cargo_incremental(ports, tmp_path, tree, given, expected):
    stub = tmp_path / "stub"
    ports.files.ensure_folder(stub)
    cargo = stub / "cargo"
    ports.files.write_atomic(cargo, "cargo", mode=0o755)
    env = {
        "PATH": f"{stub}:/usr/bin:/bin",
        "HOME": str(tmp_path),
        "GIT_CEILING_DIRECTORIES": str(tmp_path),
        "CODETEAM_QUEUE_DIR": str(tmp_path / "run" / "queue"),
        "CODETEAM_BUILDQ_TICKET": "t1",
        "RECORD": str(tmp_path / "record"),
    }
    if given is not None:
        env["CARGO_INCREMENTAL"] = given
    team = tmp_path / "team-x"
    for name in ("wo/buildq/order-1", "zwt/buildq", "jj-integration"):
        folder = team / name
        ports.git.init(str(folder))
    ports.cwd = team / tree
    ports.env.update(env)
    argv = command(ports, "cargo", ["build"])
    assert argv == [str(cargo), "build"]
    assert ports.env["CARGO_INCREMENTAL"] == expected
