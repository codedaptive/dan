# codechi:test zit
"""retire_old_jobs: the old-prefix job of the label first, then each found label once, stopping at the first still
loaded; every found plist of a label tried is removed, retired or not. Shared's retire_old_label runs for real against
a fake launchctl."""
import plistlib
from pathlib import Path

import pytest
from dan.buildq.retire_old_jobs import retire_old_jobs

LABEL = "com.codeteam.codeteam-buildq"
PROGRAM = "/checkout/bin/codeteam-buildq"


@pytest.mark.parametrize("files,prints,loaded,targets,left", [
    pytest.param({"x.plist": "com.bob.codeteam-jj-buildq"}, [], None,
                 ["com.bob.codeteam-buildq", "com.bob.codeteam-jj-buildq"], [], id="derived-first"),
    pytest.param({"com.bob.codeteam-buildq.plist": "com.bob.codeteam-buildq", "a.plist": "com.bob.x-buildq",
                  "b.plist": "com.bob.x-buildq"},
                 [], None, ["com.bob.codeteam-buildq", "com.bob.x-buildq"], [], id="deduplicated"),
    pytest.param({"x.plist": "com.bob.codeteam-jj-buildq"}, [0], "com.bob.codeteam-buildq",
                 ["com.bob.codeteam-buildq"], ["x.plist"], id="derived-refused-stops"),
    pytest.param({"a.plist": "com.bob.a-buildq", "b.plist": "com.bob.b-buildq"}, [113, 0], "com.bob.a-buildq",
                 ["com.bob.codeteam-buildq", "com.bob.a-buildq"], ["b.plist"], id="first-found-refused-stops"),
])
def test_retire_old_jobs(files, prints, loaded, targets, left, tmp_path, ports):
    for name, label in files.items():
        ports.files.write_atomic(tmp_path / name, plistlib.dumps({"Label": label, "ProgramArguments": [PROGRAM]}))
    fake = ports.launchd
    if loaded:
        fake.loaded[loaded] = object()
        fake.refuse_unload.add(loaded)
    assert retire_old_jobs(LABEL, Path(PROGRAM), tmp_path, fake) == loaded
    assert [label for action, label in fake.actions if action == "bootout"] == targets
    assert ports.files.list_folder(tmp_path) == left
