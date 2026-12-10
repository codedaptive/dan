"""Receipt conflicts on the ccwuji join interface."""
import contextlib
import subprocess
from types import SimpleNamespace

import pytest

import codeteam_jj as layer


@pytest.mark.parametrize("files,zone_files,expected", [
    pytest.param(
        ("validation/jin/present", "validation/jin/missing"),
        {"validation/jin/present": b"zone\x00receipt\n"},
        layer.JoinResult("moved", {}), id="validation-jin-receipts",
    ),
    pytest.param(
        (".jin/present", ".jin/missing"), {".jin/present": b"zone\xffreceipt\n"},
        layer.JoinResult("moved", {}), id="dot-jin-receipts",
    ),
    pytest.param(
        ("pkg/validation/jin/file",), {"pkg/validation/jin/file": b"zone bytes"},
        layer.JoinResult("conflicted", {"commit-c": ("pkg/validation/jin/file",)}), id="nested-validation-jin",
    ),
    pytest.param(
        ("pkg/.jin/file",), {"pkg/.jin/file": b"zone bytes"},
        layer.JoinResult("conflicted", {"commit-c": ("pkg/.jin/file",)}), id="nested-dot-jin",
    ),
    pytest.param(
        ("src/code.py",), {}, layer.JoinResult("conflicted", {"commit-c": ("src/code.py",)}),
        id="non-receipt",
    ),
    pytest.param(
        ("validation/jin/receipt", "src/code.py"), {"validation/jin/receipt": b"zone bytes"},
        layer.JoinResult("conflicted", {"commit-c": ("validation/jin/receipt", "src/code.py")}), id="mixed",
    ),
])
def test_join(ccwuji_case, monkeypatch, files, zone_files, expected):
    repo, _, _, _ = ccwuji_case
    folder = repo / "request"
    for name in files:
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"request bytes")

    conflict = layer.JjError("join conflicted")
    conflict.answer = {"outcome": "conflicted", "commit": "commit-c", "files": list(files)}
    answers = iter([conflict, {"outcome": "files-written", "files": list(files)},
                    {"ok": True, "outcome": "resolved"}])

    def ccwuji(*args, **kwargs):
        answer = next(answers)
        if isinstance(answer, layer.JjError):
            raise answer
        return answer

    def show(argv, **kwargs):
        assert argv[:4] == ["git", "-C", str(repo), "show"]
        assert argv[4].startswith("zone/shared:")
        value = zone_files.get(argv[4].removeprefix("zone/shared:"))
        return SimpleNamespace(returncode=0 if value is not None else 128, stdout=value or b"")

    monkeypatch.setattr(layer, "codeteam_ccwuji", ccwuji)
    monkeypatch.setattr(layer, "subprocess", SimpleNamespace(
        run=show, DEVNULL=subprocess.DEVNULL, PIPE=subprocess.PIPE))
    result = layer.join(repo, folder, "request", "zone/shared",
                        lock=lambda _: contextlib.nullcontext())

    assert result == expected
