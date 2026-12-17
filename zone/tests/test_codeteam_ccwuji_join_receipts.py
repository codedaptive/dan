# codechi:test zit
"""Receipt conflicts on the ccwuji join interface."""
import contextlib
from types import SimpleNamespace

import pytest
from dan.model.errors import JjError
from dan.model.history import (
    JoinResult,
)


@pytest.mark.parametrize("files,zone_files,expected", [
    pytest.param(
        ("validation/jin/present", "validation/jin/missing"),
        {"validation/jin/present": b"zone\x00receipt\n"},
        JoinResult("moved", {}), id="validation-jin-receipts",
    ),
    pytest.param(
        (".jin/present", ".jin/missing"), {".jin/present": b"zone\xffreceipt\n"},
        JoinResult("moved", {}), id="dot-jin-receipts",
    ),
    pytest.param(
        ("pkg/validation/jin/file",), {"pkg/validation/jin/file": b"zone bytes"},
        JoinResult("conflicted", {"commit-c": ("pkg/validation/jin/file",)}), id="nested-validation-jin",
    ),
    pytest.param(
        ("pkg/.jin/file",), {"pkg/.jin/file": b"zone bytes"},
        JoinResult("conflicted", {"commit-c": ("pkg/.jin/file",)}), id="nested-dot-jin",
    ),
    pytest.param(
        ("src/code.py",), {}, JoinResult("conflicted", {"commit-c": ("src/code.py",)}),
        id="non-receipt",
    ),
    pytest.param(
        ("validation/jin/receipt", "src/code.py"), {"validation/jin/receipt": b"zone bytes"},
        JoinResult("conflicted", {"commit-c": ("validation/jin/receipt", "src/code.py")}), id="mixed",
    ),
])
def test_join(wire, ccwuji_case, monkeypatch, files, zone_files, expected):
    repo, _, _, _ = ccwuji_case
    folder = repo / "request"
    for name in files:
        path = folder / name
        wire.files.ensure_folder(path.parent)
        wire.files.write(path, b"request bytes")

    conflict = JjError("join conflicted")
    conflict.answer = {"outcome": "conflicted", "commit": "commit-c", "files": list(files)}
    answers = iter([conflict, {"outcome": "files-written", "files": list(files)},
                    {"ok": True, "outcome": "resolved"}])

    def ccwuji(*args, **kwargs):
        answer = next(answers)
        if isinstance(answer, JjError):
            raise answer
        return answer

    def show(argv, **kwargs):
        assert argv[:4] == ["git", "-C", str(repo), "show"]
        assert argv[4].startswith("zone/shared:")
        value = zone_files.get(argv[4].removeprefix("zone/shared:"))
        return SimpleNamespace(returncode=0 if value is not None else 128, stdout=value or b"")

    monkeypatch.setattr(wire.flow.wuji, "join", ccwuji)
    monkeypatch.setattr(wire.flow.wuji, "resolve", ccwuji)
    wire.checkout = show
    result = wire(pytest.fail).join(repo, folder, "request", "zone/shared",
                        lock=lambda _: contextlib.nullcontext())

    assert result == expected
