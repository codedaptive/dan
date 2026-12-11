import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("case", ["missing", "bad-json", "non-object", "existing-object"])
def test_trust_folders(case, tmp_path, monkeypatch, load_session_module):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CODETEAM_CLAUDE_JSON", raising=False)
    cfg = tmp_path / ".claude.json"
    paths = [str(tmp_path / "one"), str(tmp_path / "two")]
    original = {
        "other": {"keep": True},
        "projects": {paths[0]: {"custom": "keep"}, "elsewhere": {"custom": 42}},
    }
    contents = {"bad-json": b'{"projects":', "non-object": b'[1]\n',
                "existing-object": json.dumps(original).encode()}
    if case != "missing":
        cfg.write_bytes(contents[case])
    lines, warnings = [], []
    host = SimpleNamespace(Path=Path, os=os, json=json, time=SimpleNamespace(sleep=lambda _: None),
                           say_line=lines.append, warn=warnings.append)
    module = load_session_module("trust/trust_folders", host)
    result = module.trust_folders(paths)

    assert isinstance(result, tuple) and len(result) == 2
    if case in ("bad-json", "non-object"):
        assert cfg.read_bytes() == contents[case]
        assert len(warnings) == 1 and str(cfg) in warnings[0]
        assert not lines
    else:
        expected = {"projects": {path: {"hasTrustDialogAccepted": True,
                                        "hasCompletedProjectOnboarding": True} for path in paths}}
        if case == "existing-object":
            expected["other"] = {"keep": True}
            expected["projects"][paths[0]]["custom"] = "keep"
            expected["projects"]["elsewhere"] = {"custom": 42}
        assert json.loads(cfg.read_text()) == expected
        assert result[0] == len(paths)
        if case == "missing":
            assert len(lines) == 1 and str(cfg) in lines[0]
            assert not warnings
