"""Make targets keep ownership in record keys and salts across runs on unchanged code."""
import json
import os
import re

from zone.conftest import run, scratch_env, write_tree

REPOS = {'a': {'README': 'readme\n',
       'bad/tests/test_bad.py': 'def test_bad():\n    assert False\n',
       'badsh/tests/b.sh': '#!/bin/bash\nexit 1\n',
       'docs/README': 'readme\n',
       'pkg/tests/test_ok.py': 'def test_ok():\n    assert True\n',
       'shpkg/tests/a.sh': '#!/bin/bash\nexit 0\n',
       'tests/c.sh': '#!/bin/bash\ntouch $mk/c-sh-ran\n',
       'tests/run.sh': '#!/bin/bash\ntouch $mk/run-sh-ran\n'},
 'b': {'Makefile': 'test-one:\n\t@touch $mk/b-own-test-one\n',
       'pkg/tests/test_ok.py': "def test_ok():\n    open('$mk/b-pytest-ran', 'w').close()\n"},
 'c': {'tests/integration/land-int.py': "open('$mk/c-int-ran', 'w').close()\n",
       'tests/unit/land-bad.py': 'import sys\nsys.exit(1)\n',
       'tests/unit/land-ok.py': "open('$mk/c-unit-ran', 'w').close()\n"}}
ROWS = """\
a|-|-|zone-test-one DIR=pkg|0|one pkg owns=|PASS|-|-|-|-|-|1 DIR=pkg passing pytest: PASS
a|-|-|zone-test-one DIR=shpkg|0|one shpkg owns=|PASS|-|-|-|-|-|2 DIR=shpkg passing shell test: PASS
a|-|-|zone-test-one DIR=bad|nz|one bad owns=|FAIL|-|test_bad|-|-|-|3 DIR=bad failing pytest: FAIL naming test_bad
a|-|-|zone-test-one DIR=badsh|nz|one badsh owns=|FAIL|-|b.sh|-|-|-|4 DIR=badsh failing shell test: FAIL naming b.sh
a|-|-|zone-test-one DIR=docs|0|one docs owns=|NO TESTS|-|-|-|-|-|5 DIR=docs (no tests): NO TESTS
a|-|-|zone-test-one DIR=nope|0|-|-|-|no tests|-|-|-|5 DIR=nope (missing): exit 0, no tests
a|pkg|-|zone-test CODETEAM_ZONE=. ZONE_TEST_FLAGS=--cached|0|suite|PASS|owns=pkg|-|-|-|-|14 zone-test --cached OWNS=pkg (env): PASS
a|pkg:bad|-|zone-test CODETEAM_ZONE=. ZONE_TEST_FLAGS=--cached|nz|suite|FAIL|owns=pkg:bad|test_bad|-|-|-|14 zone-test --cached OWNS=pkg:bad, unchanged code: runs, FAIL naming test_bad
a||-|zone-test CODETEAM_ZONE=. ZONE_TEST_FLAGS=--cached|nz|suite|FAIL|owns=|CODETEAM_OWNS|-|-|-|14 zone-test --cached OWNS empty, unchanged code: refused naming CODETEAM_OWNS
a|-|-|zone-test CODETEAM_ZONE=. CODETEAM_OWNS=pkg:shpkg:docs:README|0|suite|PASS|-|-|-|-|-|6 zone-test, owned entries pass: PASS
a|-|-|zone-test CODETEAM_ZONE=. CODETEAM_OWNS=pkg:bad|nz|suite|FAIL|-|-|-|-|-|6 zone-test, an owned entry fails: FAIL
a|-|-|zone-test-one DIR=tests|0|-|-|-|-|-|c-sh-ran|run-sh-ran|7 DIR=tests: c.sh runs, run.sh does not
a|-|-|zone-test-one DIR=pkg/tests/test_ok.py|0|one pkg/tests/test_ok.py owns=|PASS|-|-|-|-|-|8 DIR=<a .py file>: PASS
a|-|-|zone-test-one DIR=shpkg/tests/a.sh|0|one shpkg/tests/a.sh owns=|PASS|-|-|-|-|-|8 DIR=<a .sh file>: PASS
a|-|-|-C zone-test-one DIR=pkg/tests|0|one pkg/tests owns=|PASS|-|-|-|-|-|9 make -C <repo> from another folder (a fresh key): PASS
a|-|-|zone-test-one DIR=. CODETEAM_OWNS=|nz|-|-|-|CODETEAM_OWNS|-|-|-|10 DIR=. CODETEAM_OWNS= on the command line: refused naming CODETEAM_OWNS
a|pkg|-|zone-test-one DIR=.|0|-|-|-|-|-|-|-|12 DIR=. OWNS=pkg (env): exit 0
a|pkg:bad|-|zone-test-one DIR=.|nz|-|-|-|test_bad|-|-|-|12 DIR=. OWNS=pkg:bad, unchanged code: runs, fails naming test_bad
a|pkg:bad:badsh|-|zone-test-one DIR=. PYTEST_ARGS=-ktest_ok|0|one . owns=pkg:bad:badsh pytest=-ktest_ok|PASS|-|-|test_bad|-|-|12 DIR=. PYTEST_ARGS selects passing pytest and skips shell: PASS
a||-|zone-test-one DIR=.|nz|-|-|-|CODETEAM_OWNS|-|-|-|12 DIR=. OWNS empty, unchanged code: refused naming CODETEAM_OWNS
a|pkg|-|zone-test-one DIR=./|0|-|-|-|-|test_bad|-|-|13 DIR=./ OWNS=pkg: owned paths only
a||-|zone-test-one DIR=./|nz|-|-|-|CODETEAM_OWNS|-|-|-|13 DIR=./ OWNS empty: refused naming CODETEAM_OWNS
c|tests/unit/land-ok.py:tests/integration/land-*.py|unit|zone-test-one DIR=.|0|-|-|-|CODETEAM_TEST_GROUP=integration|-|c-unit-ran|c-int-ran|15 owned scripts, unit group: tests/unit's run, tests/integration's skipped with the command to run them
c|tests/unit/land-*.py|unit|zone-test-one DIR=.|nz|-|-|-|land-bad.py|-|-|-|15 an owned failing script: non-zero, names land-bad.py
c|tests/integration/land-*.py|integration|zone-test-one DIR=.|0|-|-|-|-|-|c-int-ran|-|15 owned scripts, integration group: tests/integration's run
b|-|-|zone-test-one DIR=pkg|0|one pkg|PASS|-|-|-|b-own-test-one|b-pytest-ran|11 own Makefile: its test-one runs, zone.mk's does not, key has no owns=
"""


def test_make_record_sequence(root, tmp_path):
    markers = tmp_path / "markers"
    markers.mkdir()
    stub = write_tree(tmp_path / "stub", {"tmutil": "#!/bin/sh\nexit 0\n"})
    (stub / "tmutil").chmod(0o700)
    env = scratch_env(tmp_path)
    for name in ("CLASS", "PYTEST_ARGS", "CARGO_TEST_ARGS", "SWIFT_TEST_ARGS"):
        env.pop(name, None)
    env.update(CODETEAM_HOME=str(root), PYTHONDONTWRITEBYTECODE="1", PATH=str(stub) + ":" + env["PATH"],
               GIT_CEILING_DIRECTORIES=str(tmp_path), CODETEAM_BUILDQ_LAUNCH=str(root / "zone/tests/fake-launchctl"),
               ZONE_JOB_WAIT="0", CODETEAM_BUILDQ_TICK="0.05", CODETEAM_BUILDQ_IDLE_EXIT="1", ZONE_CHECK="0",
               MAKEFILES=os.environ.get("ZONE_MK") or str(root / "zone/zone.mk"))
    for name, files in REPOS.items():
        repo = write_tree(tmp_path / name, {path: code.replace("$mk", str(markers)) for path, code in files.items()})
        for path in files:
            (repo / path).chmod(0o755)
        (repo / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n")
        for args in (("init", "-q"), ("add", "-A"), ("commit", "-qm", "initial")):
            run(["git", *args], repo, env, check=True)

    for row in ROWS.splitlines():
        name, owns, group, args, want, key, verdict, salt, has, lacks, made, not_made, label = row.split("|")
        repo = tmp_path / name
        for marker in markers.iterdir():
            marker.unlink()
        variables = env.copy()
        if owns != "-":
            variables["CODETEAM_OWNS"] = owns
        if group != "-":
            variables["CODETEAM_TEST_GROUP"] = group
        argv = args.split()
        elsewhere = argv[0] == "-C"
        if elsewhere:
            argv.insert(1, str(repo))
        result = run(["make", "--no-print-directory", *argv], tmp_path if elsewhere else repo, variables)
        output = result.stdout + result.stderr
        assert (result.returncode == 0) == (want == "0"), (label, output)
        if key != "-":
            if key == "suite":
                record = json.loads((repo / ".test-record.json").read_text())
            else:
                records = [json.loads(p.read_text()) for p in repo.glob(".test-record-*.json")]
                record = next(r for r in records if r["key"].strip() == key)
            assert record["result"] == verdict, label
        if salt != "-":
            assert json.loads((repo / ".test-record.json").read_text())["salt"] == salt, label
        assert has == "-" or re.search(has, output), (label, output)
        assert lacks == "-" or not re.search(lacks, output), (label, output)
        assert made == "-" or (markers / made).exists(), label
        assert not_made == "-" or not (markers / not_made).exists(), label
