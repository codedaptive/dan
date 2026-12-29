# codechi:test zit
from dan.contracts.program.test_agy import agy_probe


def test_agy_probe(agy_probe):
    from dan.model.driver_unavailable import DriverUnavailable

    probe, expected = agy_probe
    result = probe.probe()
    if expected is None:
        assert result is None
    else:
        assert isinstance(result, DriverUnavailable)
        assert result.driver == "agy"
        assert isinstance(result.reason, str) and result.reason.strip()
        assert expected in result.reason
