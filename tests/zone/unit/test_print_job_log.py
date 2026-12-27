# codechi:test zut
import pytest

from dan.zone.print_job_log import print_job_log


@pytest.mark.parametrize("text,expected", [
    pytest.param("a\nb\n", "a\nb\n", id="trailing-newline"),
    pytest.param("a\nb", "a\nb\n", id="missing-trailing-newline"),
    pytest.param("", "", id="empty"),
    pytest.param(None, "", id="missing-file"),
])
def test_print_job_log(zone_ports, capsys, text, expected):
    path = zone_ports.cwd / "job.log"
    if text is not None:
        zone_ports.files.write_text(path, text)
    print_job_log(path, ports=zone_ports)
    assert capsys.readouterr().out == expected
