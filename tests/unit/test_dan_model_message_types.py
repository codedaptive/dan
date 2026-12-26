# codechi:test zut
from dan.model.message_types import MESSAGE_TYPES


def test_message_types():
    assert type(MESSAGE_TYPES) is tuple
    assert MESSAGE_TYPES == (
        "REQUEST", "ANSWER", "NOTE", "STATUS", "BUG", "PUSHED", "DONE", "READY", "REPORT"
    )
