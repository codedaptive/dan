# codechi:test zit
from dan.model.driver_unavailable import DriverUnavailable

pytest_plugins = "dan.contracts.program.test_grok"


def test_grok_probe(grok_probe):
    probe, expected = grok_probe
    result = probe.probe()
    if expected is None:
        assert result is None
    else:
        assert isinstance(result, DriverUnavailable)
        assert result.driver == "grok"
        assert isinstance(result.reason, str) and result.reason.strip()
        assert expected in result.reason
