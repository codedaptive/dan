import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("case", ["absent", "success", "failure"])
def test_install_catalog(case, tmp_path, monkeypatch, load_session_module):
    monkeypatch.setenv("HOME", str(tmp_path))
    generator = tmp_path / "dev_docs/simple-machines-docs/shared/agent_catalog/v4/generate.py"
    log = tmp_path / "argv.json"
    t = SimpleNamespace(manifest=tmp_path / "example.toml", root=tmp_path / "team-root", claude_source=None)
    lines = []
    host = SimpleNamespace(Path=Path, sys=sys, subprocess=subprocess, say_line=lines.append,
                           TOOL_DIR=tmp_path / "tools")     # no agents-bundle: the generator path
    module = load_session_module("init/install_catalog", host)
    if case != "absent":
        generator.parent.mkdir(parents=True)
        generator.write_text(
            "import json, sys\n"
            f"open({str(log)!r}, 'w').write(json.dumps(sys.argv[1:]))\n"
            + ("print('boom')\nsys.exit(1)\n" if case == "failure" else "")
        )
    command = f"python3 -I {generator} example --install {t.root}"
    if case == "success":
        module.install_catalog(t)
        assert json.loads(log.read_text()) == ["example", "--install", str(t.root)]
        assert lines == [f"agents: generate.py example --install {t.root}: done"]
    else:
        with pytest.raises(SystemExit) as error:
            module.install_catalog(t)
        if case == "absent":
            assert str(error.value) == f"step 8, agents: no catalog generator at {generator}; run: {command}"
        else:
            assert f"run: {command}" in str(error.value)
            assert "boom" in str(error.value)


