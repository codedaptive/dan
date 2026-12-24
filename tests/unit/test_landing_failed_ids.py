# codechi:test zut
import json
from pathlib import Path

import pytest

from dan.landing.folders.failed_ids import failed_ids
from dan.testing.landing_folders import folder_case


@pytest.mark.parametrize("records", [
    pytest.param(["a.json", "b.json"], id="mixed-no-tests-fail"),
    pytest.param(["b.json"], id="fail-only"),
])
def test_failed_ids(records):
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
    folder = Path("/folder")
    ports.files.ensure_folder(folder)
    ports.files.write_text(folder / "a.json", json.dumps({"result": "NO TESTS", "log": "a.log"}))
    ports.files.write_text(folder / "a.log", "test-one: tests/x: no tests\n")
    ports.files.write_text(folder / "b.json", json.dumps({"result": "FAIL", "log": "b.log"}))
    ports.files.write_text(folder / "b.log", "FAILED tests/test_app.py::test_first\nFAILED tests/test_app.py::test_second\n")

    assert failed_ids(ports, folder, [{"step": "app", "outcome": "FAIL", "records": records}]) == [
        "tests/test_app.py::test_first", "tests/test_app.py::test_second",
    ]
