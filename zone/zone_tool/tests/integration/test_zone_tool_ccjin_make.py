import json
import os
import shlex

import pytest

from zone_tool.tests.conftest import ROOT, run
from zone_tool.tests.integration.conftest import _commit_tree


@pytest.mark.parametrize("jin,directory,override,group,expected_ids,manifest_style", [
    pytest.param(True, ".", False, "validation", ["v-one", "v-two"], "inline", id="jin-zone"),
    pytest.param(True, "zone", False, "validation", [], "inline", id="jin-non-zone"),
    pytest.param(True, "zone", True, "validation", [], "inline", id="jin-non-zone-stale-override"),
    pytest.param(False, "zone", False, "validation", [], "inline", id="no-jin"),
    pytest.param(True, ".", False, "unit", ["u-one"], "inline", id="jin-zone-unit"),
    pytest.param(True, ".", False, "integration", ["z-one"], "inline", id="jin-zone-integration"),
    pytest.param(True, "zone", False, "validation", [], "multiline", id="jin-multiline-root-files"),
    pytest.param(True, "zone", False, "validation", [], "tilde", id="jin-tilde-manifest"),
    pytest.param(False, "zone", True, "validation", [], "comment", id="no-jin-names-jin-toml-elsewhere"),
])
def test_zone_test_one_via_jin(tmp_path, jin, directory, override, group, expected_ids, manifest_style):
    marker = tmp_path / "stale-ran"
    repo = _commit_tree(tmp_path, {
        "Makefile": f"test-one:\n\ttouch {shlex.quote(str(marker))}\n",
        "jin.toml": "",
        "zone/sub/a.py": "x = 1\n",
    }) / "wo/team"
    manifest = tmp_path / "team.toml"
    root_files = '[\n  "jin.toml",\n]' if manifest_style == "multiline" else ('["jin.toml"]' if jin else '[]')
    manifest.write_text(('# jin.toml\n' if manifest_style == "comment" else '') + '[land]\nroot_files = ' + root_files +
                        '\n[[lanes]]\nname = "zonetool"\npath = "."\nowns = ["zone"]\n'
                        'jin_checks = { unit = ["u-one"], zone = ["z-one"], validation = ["v-one", "v-two"] }\n')
    fake = tmp_path / "fake-ccjin"
    fake.write_text('''#!/usr/bin/env python3
import json, sys
from pathlib import Path
args = sys.argv[1:]
with Path(__file__).with_name("calls.jsonl").open("a") as log:
    log.write(json.dumps(args) + "\\n")
ids = [a for a in args if a.startswith(("v-", "u-", "z-"))]
checks = [{"id": i, "kind": "test", "level": {"v": "validation", "u": "unit", "z": "zone"}[i[0]], "verdict": "proven", "answered": False,
           "receipt": "r", "ran_seconds": 0} for i in ids]
print(json.dumps({"checks": checks, "problems": [], "exit": 0, "next": "",
                  "saved": {"runs_made": 1, "runs_answered": 0}}))
''')
    fake.chmod(0o755)
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "TMPDIR": str(tmp_path),
           "CODETEAM_HOME": str(ROOT), "MAKEFILES": str(ROOT / "zone/zone.mk"), "ZONE_CCJIN": str(fake),
           "CODETEAM_MANIFEST": "~/team.toml" if manifest_style == "tilde" else str(manifest),
           "CODETEAM_SESSION": "zonetool", "CODETEAM_OWNS": "zone",
           "CODETEAM_ZONE": ".", "CODETEAM_LEDGER_ROOT": str(tmp_path), "CODETEAM_BUILDQ_TICKET": "in-place",
           "CODETEAM_LANDING": "1", "ZONE_CHECK": "0", "PYTHONDONTWRITEBYTECODE": "1"}
    if override:
        env["ZONE_TEST_ONE_CMD"] = f"touch {shlex.quote(str(marker))}"
    result = run(["make", "--no-print-directory", "zone-test-one", f"DIR={directory}", f"GROUP={group}"], repo, env)
    assert result.returncode == 0, result.stdout + result.stderr
    log = tmp_path / "calls.jsonl"
    calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    if jin and directory == ".":
        assert [call for call in calls if call[0] == "run"] == [["run", *expected_ids, "--json"]]
    assert marker.exists() is (not jin)
    if not jin:
        assert calls == []
    elif directory != ".":
        assert all("test-one DIR=" not in word for call in calls for word in call)
        command_calls = [call for call in calls if call[:3] == ["run", "--json", "--"]]
        assert len(command_calls) == 1
        assert command_calls[0][-2] == "-c"
        assert command_calls[0][-1].endswith(f"{ROOT / 'bin/zone-tool'} test-one zone")
