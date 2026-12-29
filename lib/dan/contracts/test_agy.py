# codechi:test zit
from dan.model.driver_unavailable import DriverUnavailable

pytest_plugins = "dan.contracts.program.test_agy"


def test_agy_probe(agy_probe):
    probe, expected = agy_probe
    result = probe.probe()
    if expected is None:
        assert result is None
    else:
        assert isinstance(result, DriverUnavailable)
        assert result.driver == "agy"
        assert isinstance(result.reason, str) and result.reason.strip()
        assert expected in result.reason
