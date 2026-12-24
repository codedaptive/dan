"""Pytest entry for --codeteam-kind and its unit collection probe."""
import json
import os
import pytest
import subprocess
import sys
import tempfile
from pathlib import Path
from dan.paths.moves import KINDS, folder_kind
from dan.testsel.kinds import KIND_OPTION, PROBE_OPTION, probe_args, selected_by_kind


PROBE_OUTPUT_LINES = 20


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("codeteam kinds")
    group.addoption(KIND_OPTION, choices=KINDS, default=None,
                    help="run only this test kind; unnamed tests are ZUTs, run only in the unit run")
    group.addoption(PROBE_OPTION, default=None, help="internal: write the nodeids a unit run would run to this file")


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    probe_file = config.getoption(PROBE_OPTION)
    if probe_file:
        _write_unit_nodeids(Path(probe_file), items)
        return
    kind = config.getoption(KIND_OPTION)
    if kind:
        _select(config, items, kind)


def _write_unit_nodeids(probe_file: Path, items: list[pytest.Item]) -> None:
    try:
        from _pytest.skipping import evaluate_skip_marks
    except ImportError as error:
        raise pytest.UsageError(f"codeteam kinds: cannot read skip marks ({error}); no kind can be selected")
    running = [item.nodeid for item in items if not _skipped(item, evaluate_skip_marks)]
    probe_file.write_text(json.dumps(running))


def _skipped(item: pytest.Item, evaluate_skip_marks) -> bool:
    return (evaluate_skip_marks(item) is not None
            or getattr(getattr(item, "obj", None), "__unittest_skip__", False)
            or getattr(getattr(item, "cls", None), "__unittest_skip__", False))


def _select(config: pytest.Config, items: list[pytest.Item], kind: str) -> None:
    root = config.invocation_params.dir
    kinds = [folder_kind(Path(os.path.relpath(item.path, root)).as_posix()) for item in items]
    unit_run = _probe_unit_run(config) if kind != "unit" and None in kinds else set()
    keep = [selected_by_kind(kind, group, item.nodeid, unit_run) for item, group in zip(items, kinds)]
    kept = [item for item, keeps in zip(items, keep) if keeps]
    dropped = [item for item, keeps in zip(items, keep) if not keeps]
    if dropped:
        config.hook.pytest_deselected(items=dropped)
    items[:] = kept
    config.get_terminal_writer().line(
        f"codeteam kinds: group {kind}: {len(kept)} selected, {len(dropped)} deselected "
        "(unnamed tests are ZUTs, unit run only)")


def _probe_unit_run(config: pytest.Config) -> set[str]:
    env = {**os.environ, "CODETEAM_TEST_GROUP": "unit", "GROUP": "unit"}
    with tempfile.TemporaryDirectory(prefix="codeteam-kinds-") as folder:
        probe_file = Path(folder) / "unit-nodeids.json"
        command = [sys.executable, str(Path(__file__).resolve().parents[3] / "bin/zone-pytest"),
                   "--collect-only", "-q", "-p", "no:cacheprovider",
                   f"{PROBE_OPTION}={probe_file}", *probe_args(config.invocation_params.args)]
        result = subprocess.run(command, cwd=config.invocation_params.dir, env=env, capture_output=True, text=True)
        if not probe_file.exists():
            tail = "\n".join((result.stdout + result.stderr).splitlines()[-PROBE_OUTPUT_LINES:])
            raise pytest.UsageError(f"codeteam kinds: the unit probe wrote no nodeids (exit {result.returncode}); "
                                    f"no kind can be selected. Its last output:\n{tail}")
        return set(json.loads(probe_file.read_text()))
