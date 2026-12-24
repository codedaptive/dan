# codechi:test zut
import pytest

from dan.model.errors import PublishRefused, WujiRefused
from dan.testing.wujiflow import fake_workflow
from dan.wujiflow.api import Workflow


@pytest.mark.parametrize("found_present", [
    pytest.param(True, id="publish-found"),
    pytest.param(False, id="publish-unknown"),
])
def test_publish_origin_moved(tmp_path, found_present):
    flow = fake_workflow(Workflow, tmp_path)
    git = flow.git
    expected = git.commit(tmp_path, "base", allow_empty=True)
    target = git.commit(tmp_path, "target", allow_empty=True)
    found = git.commit(tmp_path, "origin", allow_empty=True)
    git.create_branch(tmp_path, "integration", target)
    git.update_ref(tmp_path, "refs/heads/main", expected)
    answer = {"outcome": "origin-moved"}
    if found_present:
        answer["found"] = found

    class Wuji:
        def publish(self, cwd, *, push):
            raise WujiRefused(answer)

    flow.wuji = Wuji()
    with pytest.raises(PublishRefused) as error:
        flow.publish(tmp_path, "main", "integration", expected)

    assert error.value.base == "main"
    assert error.value.expected == expected
    assert error.value.position == (found if found_present else None)
    if found_present:
        assert found in str(error.value)
    else:
        assert "unknown" in str(error.value)
        assert expected not in str(error.value)
    assert git.revision(tmp_path, "main") == expected
