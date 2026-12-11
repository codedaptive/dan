"""Receipt settlement through the history facade."""
import json
import subprocess
from types import SimpleNamespace

import pytest

import codeteam_jj as layer


@pytest.mark.parametrize("files,zone_files,expected,contents", [
    pytest.param(
        ("validation/jin/present", "validation/jin/missing"),
        {"validation/jin/present": b"zone\x00receipt\n"}, True,
        {"validation/jin/present": b"zone\x00receipt\n", "validation/jin/missing": None},
        id="validation-jin-receipts",
    ),
    pytest.param(
        (".jin/present", ".jin/missing"), {".jin/present": b"zone\xffreceipt\n"}, True,
        {".jin/present": b"zone\xffreceipt\n", ".jin/missing": None}, id="dot-jin-receipts",
    ),
    pytest.param(
        ("pkg/validation/jin/file",), {"pkg/validation/jin/file": b"zone bytes"}, False,
        {"pkg/validation/jin/file": b"request bytes"}, id="nested-validation-jin",
    ),
    pytest.param(
        ("pkg/.jin/file",), {"pkg/.jin/file": b"zone bytes"}, False,
        {"pkg/.jin/file": b"request bytes"}, id="nested-dot-jin",
    ),
    pytest.param(("src/code.py",), {}, False, {"src/code.py": b"request bytes"}, id="non-receipt"),
    pytest.param(("validation/jin/actor",), {"validation/jin/actor": b"zone bytes"}, True,
                 {"validation/jin/actor": b"zone bytes"}, id="resolve-with-actor"),
    pytest.param(
        ("validation/jin/receipt", "src/code.py"), {"validation/jin/receipt": b"zone bytes"}, False,
        {"validation/jin/receipt": b"request bytes", "src/code.py": b"request bytes"}, id="mixed",
    ),
])
def test_settle_receipts(ccwuji_case, monkeypatch, files, zone_files, expected, contents):
    repo, calls, answers, run = ccwuji_case
    folder = repo / "request"
    for name in files:
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"request bytes")

    actor = "codeteam-land" if files == ("validation/jin/actor",) else None
    args = ("resolve", "--json", *( ("--actor", actor) if actor else ()))
    responses = iter([(1, json.dumps({"verb": "resolve", "ok": False, "outcome": "files-written", "files": list(files)})),
                      (0, json.dumps({"verb": "resolve", "ok": True, "outcome": "moved"}))])
    def sequenced(argv, **kwargs):
        answers[tuple(argv[1:])] = next(responses)
        return run(argv, **kwargs)

    def show(argv, **kwargs):
        assert argv[:4] == ["git", "-C", str(repo), "show"]
        assert argv[4] in [f"base-ref:{name}" for name in files]
        value = zone_files.get(argv[4].removeprefix("base-ref:"))
        return SimpleNamespace(returncode=0 if value is not None else 128, stdout=value or b"")

    monkeypatch.setattr(layer, "subprocess", SimpleNamespace(
        run=show, DEVNULL=subprocess.DEVNULL, PIPE=subprocess.PIPE))
    result = failure = None
    try:
        result = layer.settle_receipts(repo, folder, "base-ref", run=sequenced, **({"actor": actor} if actor else {}))
    except TypeError as caught:
        failure = caught
    assert failure is None, str(failure)
    assert result is expected
    assert calls == [([layer.CCWUJI, *args], folder)] * (2 if expected else 1)
    for name, value in contents.items():
        path = folder / name
        assert (path.read_bytes() if path.exists() else None) == value
