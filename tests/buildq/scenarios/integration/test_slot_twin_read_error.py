# codechi:test zit
import pytest
from dan.buildq.slot.always_refused import AlwaysRefused
from dan.buildq.slot.client import command
from dan.paths.env_name import env_name
from dan.testing.buildq import child


@pytest.mark.parametrize("no_fallback", [False, True], ids=["fallback", "no-fallback"])
def test_joined_twin_read_error_preserves_job(ports, world, cargo, fail_job_reads, no_fallback):
    twin = world.q / "twin.json"
    pid = child(ports.proc, 0, 60)
    world.put("twin", kind="slot", state="queued", tool="cargo", command=["cargo", "build"],
              worktree="/work/team-x/proj", cwd="/work/team-x/proj", pid=pid)
    original = ports.files.read_bytes(twin)
    failed_reads = fail_job_reads(1, twin, skip=2)
    if no_fallback:
        ports.env[env_name("CODETEAM_SLOT_NO_FALLBACK")] = "1"
        with pytest.raises(AlwaysRefused) as refused:
            command(ports, "cargo", ["build"])
        assert refused.value.code == 7
        assert refused.value.job_file is None
    else:
        assert command(ports, "cargo", ["build"]) == [cargo, "build"]
    assert failed_reads == [twin]
    assert ports.files.glob(world.q, "*.json") == [twin]
    assert ports.files.read_bytes(twin) == original
