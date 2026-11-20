"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import pytest

loader = importlib.machinery.SourceFileLoader('cl_read_load', str(Path(__file__).resolve().parents[2] / 'bin/codeteam-land'))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, 'run', return_value=SimpleNamespace(stdout='', returncode=0)):
    loader.exec_module(cl)


def test_missing_log_has_no_rows(tmp_path):
    assert cl.load_log_rows(SimpleNamespace(dir=tmp_path)) == []


def test_all_log_rows_in_order(tmp_path):
    (tmp_path / 'load-failures.jsonl').write_text('{"kind":"load failure","test":"a"}\n{"kind":"fix request","test":"a"}\n')
    assert cl.load_log_rows(SimpleNamespace(dir=tmp_path)) == [{'kind': 'load failure', 'test': 'a'}, {'kind': 'fix request', 'test': 'a'}]


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-q']))
