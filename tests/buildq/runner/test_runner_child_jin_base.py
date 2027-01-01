# codechi:test zut
from unittest.mock import Mock

import pytest

from dan.paths.env_name import env_name
from dan.testing.buildq import child


@pytest.mark.parametrize("queued,passed", [
    pytest.param({"jin_base": "queued-base-645e6e98a"}, {"base": "queued-base-645e6e98a"}, id="queued"),
    pytest.param({"jin_base": ""}, {}, id="empty"),
    pytest.param({}, {}, id="missing"),
])
def test_runner_child_jin_base(ports, world, runner, queued, passed):
    manifest = world.q.parent / "job.toml"
    ports.files.write_text(manifest, "[land]\njin = 2\n")
    ports.jin = Mock()
    ports.jin.start_prove.side_effect = lambda *args, **kwargs: child(ports.proc, 5)
    job = world.put("T", env={env_name("CODETEAM_MANIFEST"): str(manifest)}, command=["pytest"], **queued)

    runner.start(job)
    runner.reconcile_run(world.read("T"), {})

    assert world.read("T")["repeats"] == 1
    launches = ports.jin.start_prove.call_args_list
    assert [{key: value for key, value in launch.kwargs.items() if key == "base"}
            for launch in launches] == [passed, passed]
