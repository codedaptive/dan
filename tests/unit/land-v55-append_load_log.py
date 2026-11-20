"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import pytest

loader = importlib.machinery.SourceFileLoader('cl_append_load', str(Path(__file__).resolve().parents[2] / 'bin/codeteam-land'))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, 'run', return_value=SimpleNamespace(stdout='', returncode=0)):
    loader.exec_module(cl)


def test_appends_json_lines_without_overwriting(tmp_path):
    team = SimpleNamespace(dir=tmp_path)
    path = tmp_path / 'load-failures.jsonl'
    path.write_text('{"kind":"old"}\n')
    cl.append_load_log(team, {'kind': 'load failure', 'test': 'a'})
    assert [json.loads(line) for line in path.read_text().splitlines()] == [{'kind': 'old'}, {'kind': 'load failure', 'test': 'a'}]


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-q']))
