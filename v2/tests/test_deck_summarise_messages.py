# codechi:test zut
import pytest

from dan.deck.collect._summarise_messages import _summarise_messages


class PreviewDB:
    def __init__(self, row):
        self.row = row

    def previews(self, limit, characters):
        return [self.row]

    def latest_id(self):
        return 1


@pytest.mark.parametrize(
    "fields,expected",
    [
        pytest.param({"note": "forward to beta failed: connection refused", "state": "queued"},
                     "forward to beta failed: connection refused", id="failed-forward"),
        pytest.param({"note": "forwarded to beta", "state": "delivered"}, "forwarded to beta", id="forwarded"),
        pytest.param({"note": "queued for omega", "state": "delivered"}, "queued for omega", id="queued-for"),
        pytest.param({"note": "held by guard"}, None, id="other-note"),
        pytest.param({"note": None}, None, id="none-note"),
        pytest.param({}, None, id="missing-note"),
    ],
)
def test_summarise_messages_forward_notes(fields, expected):
    row = {"id": 1, "ts": "2026-12-22T12:00:00", "sender": "alpha", "kind": "REQUEST",
           "recipient": "beta", "target": "beta", "body": "check the dialog", **fields}
    counts = {"hourly": [0] * 24, "senders": {}, "recipients": {}, "broadcasts": 0,
              "delivered": 0, "by_target": {}}
    summary = _summarise_messages(PreviewDB(row), 0, counts, {})
    for key in ("recent", "last"):
        assert len(summary[key]) == 1
        if expected is None:
            assert "note" not in summary[key][0]
        else:
            assert summary[key][0]["note"] == expected
