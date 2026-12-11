"""pytest_addoption: the plugin's two command-line options, for codeteam_kinds_pytest.pytest_addoption."""

host: object  # a live view of share/codeteam_kinds_pytest.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_kinds_pytest's behalf


def pytest_addoption(parser: host.pytest.Parser) -> None:
    group = parser.getgroup("codeteam kinds")
    group.addoption(host.KIND_OPTION, choices=host.KINDS, default=None,
                    help="run only this test kind; unnamed tests are ZUTs, run only in the unit run")
    group.addoption(host.PROBE_OPTION, default=None, help="internal: write the nodeids a unit run would run to this file")
