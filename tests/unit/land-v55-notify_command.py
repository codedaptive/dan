"""Command rendering quotes message fields and optionally marks fresh requests."""
import importlib.machinery
import importlib.util
import shlex
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

loader = importlib.machinery.SourceFileLoader(
    "cl_notify_command_test", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_notify_command_quotes_fields_and_marks_fresh():
    command = cl.notify_command("echo {fresh} {kind} {to} {text}", "Kong's team", "REQUEST", "two words; echo bad", True)
    assert command == "echo --fresh REQUEST 'Kong'\"'\"'s team' 'two words; echo bad'"
    assert shlex.split(command) == ["echo", "--fresh", "REQUEST", "Kong's team", "two words; echo bad"]


def test_notify_command_renders_unmarked():
    command = cl.notify_command("echo {fresh} {kind} {to} {text}", "Kong", "REQUEST", "two words", False)
    assert command == "echo  REQUEST Kong 'two words'"
    assert shlex.split(command) == ["echo", "REQUEST", "Kong", "two words"]


def test_notify_command_old_template_accepts_fresh_without_marking():
    command = cl.notify_command("echo {kind} {to} {text}", "Kong", "REQUEST", "two words", True)
    assert command == "echo REQUEST Kong 'two words'"
    assert shlex.split(command) == ["echo", "REQUEST", "Kong", "two words"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
