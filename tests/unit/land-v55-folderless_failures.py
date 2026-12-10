"""folderless_failures keeps a folderless zone's failure value and drops everything else."""

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_folderless_failures_test", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize("zones, folders, previous, expected", [
    pytest.param(["gone"], set(), {"gone": "failed: boom"}, {"gone": "failed: boom"}, id="failed"),
    pytest.param(["gone"], set(), {"gone": "published: requests"}, {"gone": "published: requests"}, id="published"),
    pytest.param(["gone"], set(), {"gone": "failed-after-publish"}, {"gone": "failed-after-publish"}, id="failed-after-publish"),
    pytest.param(["gone"], set(), {"gone": "conflicted"}, {"gone": "conflicted"}, id="conflicted"),
    pytest.param(["gone"], set(), {"gone": "refused@0123456789ab: no squash-of"}, {"gone": "refused@0123456789ab: no squash-of"}, id="refused"),
    pytest.param(["gone"], set(), {"gone": "published: refused@0123456789ab: no squash-of"}, {"gone": "published: refused@0123456789ab: no squash-of"}, id="published-refused"),
    pytest.param(["gone"], set(), {"gone": "later"}, {}, id="put-off"),
    pytest.param(["here"], {"here"}, {"here": "failed: boom"}, {}, id="has-folder"),
    pytest.param(["gone"], set(), {"gone": "failed: boom", "other": "failed: x"}, {"gone": "failed: boom"}, id="outside-zones"),
    pytest.param(["gone"], {"other"}, {"gone": 3}, {}, id="non-string"),
])
def test_folderless_failures(zones, folders, previous, expected):
    assert cl.folderless_failures(zones, folders, previous) == expected


def test_snapshot_excludes_folder_that_exists_on_disk(tmp_path, monkeypatch):
    (tmp_path / "zwt/here").mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    assert cl.folderless_failures(["here"], set(), {"here": "failed: boom"}) == {"here": "failed: boom"}


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
