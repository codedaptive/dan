# codechi:test zut
import pytest

from dan.runtime.may_ask import may_ask


WITH_DESIGNER = {
    "orc_name": "Orc-T",
    "assistants": [
        {"name": "Designer-T", "role": "designer"},
        {"name": "Director-T", "agent": "director"},
        {"name": "Helper-T", "agent": "helper"},
    ],
}
WITHOUT_DESIGNER = {
    "orc_name": "Orc-T",
    "assistants": [
        {"name": "Director-T", "agent": "director"},
        {"name": "Helper-T", "agent": "helper"},
    ],
}


@pytest.mark.parametrize("manifest, me, expected", [
    pytest.param(WITH_DESIGNER, "Director-T", True, id="director-allowed"),
    pytest.param(WITH_DESIGNER, "Helper-T", False, id="ordinary-refused"),
    pytest.param(WITH_DESIGNER, "Designer-T", True, id="designer-allowed"),
    pytest.param(WITH_DESIGNER, "orc", False, id="orc-refused-with-designer"),
    pytest.param(WITHOUT_DESIGNER, "Orc-T", True, id="orc-allowed-without-designer"),
    pytest.param(WITH_DESIGNER, "", True, id="terminal"),
    pytest.param(WITH_DESIGNER, "ccdan", True, id="ccdan-allowed"),
    pytest.param(WITH_DESIGNER, "codeteam", False, id="codeteam-ordinary"),
])
def test_may_ask(manifest, me, expected):
    assert may_ask(manifest, me) is expected
