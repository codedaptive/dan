"""_select: keep the items of one test kind and deselect the rest, for codeteam_kinds_pytest._select."""

host: object  # a live view of share/codeteam_kinds_pytest.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_kinds_pytest's behalf


def _select(config: host.pytest.Config, items: list[host.pytest.Item], kind: str) -> None:
    kinds = [(item, host.folder_kind(host.Path(host.os.path.relpath(item.path, config.invocation_params.dir)).as_posix())) for item in items]
    if kind == "unit":
        keep = [item_kind in (None, "unit") for _, item_kind in kinds]
    else:
        unit_run = host._probe_unit_run(config) if any(item_kind is None for _, item_kind in kinds) else set()
        keep = [item_kind == kind or (item_kind is None and item.nodeid not in unit_run) for item, item_kind in kinds]
    kept = [item for item, keeps in zip(items, keep) if keeps]
    dropped = [item for item, keeps in zip(items, keep) if not keeps]
    if dropped:
        config.hook.pytest_deselected(items=dropped)
    items[:] = kept
    config.get_terminal_writer().line(
        f"codeteam kinds: group {kind}: {len(kept)} selected, {len(dropped)} deselected "
        "(unnamed tests are ZUTs, unit run only)")
