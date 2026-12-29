# codechi:test zit
from dan.contracts.program.test_grok import grok_probe


def test_grok_probe(grok_probe):
    from dan.model.driver_unavailable import DriverUnavailable

    probe, expected = grok_probe
    result = probe.probe()
    if expected is None:
        assert result is None
    else:
        assert isinstance(result, DriverUnavailable)
        assert result.driver == "grok"
        assert isinstance(result.reason, str) and result.reason.strip()
        assert expected in result.reason
