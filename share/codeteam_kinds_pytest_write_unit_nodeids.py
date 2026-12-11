"""_write_unit_nodeids: the probe's list of collected, unskipped nodeids, for codeteam_kinds_pytest._write_unit_nodeids."""

host: object  # a live view of share/codeteam_kinds_pytest.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_kinds_pytest's behalf


def _write_unit_nodeids(probe_file: host.Path, items: list[host.pytest.Item]) -> None:
    try:
        from _pytest.skipping import evaluate_skip_marks
    except ImportError as error:
        raise host.pytest.UsageError(f"codeteam kinds: cannot read skip marks ({error}); no kind can be selected")
    running = [item.nodeid for item in items if not _skipped(item, evaluate_skip_marks)]
    probe_file.write_text(host.json.dumps(running))


def _skipped(item: host.pytest.Item, evaluate_skip_marks) -> bool:
    return (evaluate_skip_marks(item) is not None
            or getattr(getattr(item, "obj", None), "__unittest_skip__", False)
            or getattr(getattr(item, "cls", None), "__unittest_skip__", False))
