"""pytest_collection_modifyitems: the probe write or the kind selection, for codeteam_kinds_pytest.pytest_collection_modifyitems."""

host: object  # a live view of share/codeteam_kinds_pytest.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_kinds_pytest's behalf


@host.pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config: host.pytest.Config, items: list[host.pytest.Item]) -> None:
    probe_file = config.getoption(host.PROBE_OPTION)
    if probe_file:
        host._write_unit_nodeids(host.Path(probe_file), items)
        return
    kind = config.getoption(host.KIND_OPTION)
    if kind:
        host._select(config, items, kind)
