# codechi:test zut
import pytest

from dan.buildq.slot.job_origin import job_origin
from dan.paths.env_name import env_name


@pytest.mark.parametrize(
    "env, expected",
    [
        pytest.param(
            {env_name("CODETEAM_SESSION"): "Coord-land"},
            {"source": "manual", "zone": None, "session": "Coord-land"},
            id="session-only",
        ),
        pytest.param(
            {env_name("CODETEAM_JOB_SOURCE"): "review-sweep", env_name("CODETEAM_JOB_ZONE"): "land"},
            {"source": "review-sweep", "zone": "land", "session": None},
            id="named-producer",
        ),
        pytest.param(
            {env_name("CODETEAM_JOB_SOURCE"): "ting-queue-run", env_name("CODETEAM_SESSION"): "buildq"},
            {"source": "ting-queue-run", "zone": None, "session": "buildq"},
            id="producer-with-session",
        ),
        pytest.param({}, {"source": None, "zone": None, "session": None}, id="unknown"),
        pytest.param(
            {env_name("CODETEAM_ZONE"): "lib/dan/buildq", env_name("CODETEAM_SESSION"): "buildq"},
            {"source": "manual", "zone": None, "session": "buildq"},
            id="lane-folder-not-zone",
        ),
        pytest.param(
            {env_name("CODETEAM_JOB_SOURCE"): "", env_name("CODETEAM_JOB_ZONE"): "", env_name("CODETEAM_SESSION"): ""},
            {"source": None, "zone": None, "session": None},
            id="empty-values",
        ),
    ],
)
def test_job_origin(env, expected):
    assert job_origin(env) == expected
