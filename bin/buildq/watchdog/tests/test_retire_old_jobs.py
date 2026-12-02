"""retire_old_jobs: the old-prefix job of the label first, then each found label once, stopping at the first still
loaded; every found plist of a label tried is removed, retired or not. Shared's retire_old_label runs for real against
a fake launchctl."""
from pathlib import Path
import plistlib
import runpy
from unittest.mock import patch

import pytest


SETUP = runpy.run_path(str(Path(__file__).with_name("conftest.py")))
SETUP["load_watchdog"]()
retire_old_jobs = SETUP["module"]("retire_old_jobs").retire_old_jobs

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
def test_retire_old_jobs(files, prints, loaded, targets, left, tmp_path):
    for name, label in files.items():
        (tmp_path / name).write_bytes(plistlib.dumps({"Label": label, "ProgramArguments": [PROGRAM]}))
    fake = SETUP["FakeLaunchctl"](prints=prints)
    with patch("subprocess.run", side_effect=fake.run), patch("time.sleep", side_effect=fake.sleep):
        assert retire_old_jobs(LABEL, Path(PROGRAM), tmp_path, 1234) == loaded
    assert [argv[2] for argv, _ in fake.calls if argv[1] == "bootout"] == [f"gui/1234/{t}" for t in targets]
    assert sorted(path.name for path in tmp_path.iterdir()) == left
