import pytest


@pytest.fixture
def flow(tmp_path):
    from dan.testing.wujiflow import fake_workflow
    from dan.wujiflow.api import Workflow

    return fake_workflow(Workflow, tmp_path)
