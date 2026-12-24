import subprocess
from pathlib import Path

import pytest


@pytest.fixture
def flow(tmp_path):
    from dan.testing.wujiflow import fake_workflow
    from dan.wujiflow.api import Workflow

    return fake_workflow(Workflow, tmp_path)


@pytest.fixture
def apple_python():
    python = Path('/usr/bin/python3')
    if not python.exists() or subprocess.run(
        [str(python), '-c', 'import sys; sys.exit(sys.version_info >= (3, 11))'], capture_output=True,
    ).returncode != 0:
        pytest.skip('/usr/bin/python3 is absent or is Python 3.11 or newer')
    return python
