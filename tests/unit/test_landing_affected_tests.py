import json
from collections import Counter
from fnmatch import fnmatchcase
from pathlib import Path
from types import SimpleNamespace

import pytest

UNRESOLVED = {"kind": "unresolved", "detail": "7 unresolved references named sys"}
NOT_INDEXED = {"kind": "not-indexed", "detail": "4 files not in the index"}


@pytest.mark.parametrize("listed,on_disk,sets,globs,answers,refusal,tests", [
    (["app/own.py", "app/zone.py"], {"app/own.py", "app/zone.py"}, [["app/own.py"], ["app/zone.py"]],
     [], ["app/test_own.py"], None, [["app/test_own.py"], ["app/test_own.py"]]),
    (["app/own.py"], {"app/own.py", "app/new.py"}, [["app/own.py"], ["app/new.py"]],
     [], ["app/test_own.py"], "app/new.py", None),
    (["app/own.py"], {"app/own.py"}, [["app/own.py"], ["app/gone.py"]],
     [], ["app/test_own.py"], None, [["app/test_own.py"], ["app/test_own.py"]]),
    (["app/own.py"], {"app/own.py", "README.md"}, [["app/own.py"], ["README.md"]],
     [], ["app/test_own.py"], None, [["app/test_own.py"], ["app/test_own.py"]]),
    ([], {"app/own.py"}, [["app/own.py"], []], [], [], "no indexed files", None),
    (["app/own.py"], {"app/own.py"}, [["app/own.py"]], ["*_spec.py"],
     ["app/test_own.py", "app/test_spec.py", "app/check_spec.py"], None,
     [["app/test_own.py", "app/test_spec.py", "app/check_spec.py"]]),
    (["app/own.py"], {"app/own.py"}, [["app/own.py"]], ["*_test.py"],
     ["v2/smoke/run_restart_test.py"], None, [["v2/smoke/run_restart_test.py"]]),
    (["app/own.py"], {"app/own.py"}, [["app/own.py"]], [], ["app/test_own.py"], None, [["app/test_own.py"]]),
    (["app/own.py"], {"app/own.py"}, [["app/own.py"]], ["*_slow.py"], ["app/test_own.py"], "unresolved", None),
    ([], set(), [[], []], [], [], None, [[], []]),
], ids=["merged-per-set", "code-file-missing", "deleted-not-missing", "document-not-missing", "empty-listing",
        "team-glob-merge", "suffix-test-glob", "defaults-only", "unresolved-stops", "empty-sets-no-globs"])
def test_affected_tests(listed, on_disk, sets, globs, answers, refusal, tests):
    from dan.landing.folders.affected_tests import DEFAULT_TEST_GLOBS, affected_tests

    assert DEFAULT_TEST_GLOBS == ("test_*.py", "*_test.*", "*_tests.*", "*Tests.swift", "tests.rs")
    folder = Path("/work/rwt")
    asked = []

    def run_tool(argv):
        verb = argv[1]
        if verb == "files":
            out = {"files": [{"path": path} for path in listed]}
        elif verb == "affected":
            glob = argv[argv.index("--filter") + 1]
            asked.append((glob, tuple(arg for arg in argv if any(arg in files for files in sets))))
            reasons = [NOT_INDEXED] if glob == DEFAULT_TEST_GLOBS[0] else [UNRESOLVED] if glob == "*_slow.py" else []
            out = {"affectedTests": [path for path in answers if fnmatchcase(Path(path).name, glob)],
                   "completeness": {"reasons": reasons}}
        else:
            out = {}
        return SimpleNamespace(returncode=0, stdout=json.dumps(out), stderr="")

    ports = SimpleNamespace(ting="ccting", run_tool=run_tool,
                            files=SimpleNamespace(exists=lambda path: str(path.relative_to(folder)) in on_disk))
    if refusal:
        with pytest.raises(RuntimeError, match=refusal):
            affected_tests(ports, folder, sets, globs)
        return
    assert affected_tests(ports, folder, sets, globs) == tests
    filters = [*DEFAULT_TEST_GLOBS, *globs]
    assert {glob for glob, _ in asked} == (set(filters) if any(sets) else set())
    assert Counter(asked) == Counter((glob, tuple(files)) for files in sets if files for glob in filters)
