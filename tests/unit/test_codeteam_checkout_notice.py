import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_checkout_notice import checkout_notice


@pytest.mark.parametrize("existing", [False, True], ids=["first-failure", "existing-marker"])
def test_checkout_notice(tmp_path, existing):
    sent = []
    marker = tmp_path / "queue-batch-checkout.json"
    if existing:
        marker.write_text("first\n")
        assert checkout_notice(marker, ["a"], "c", "error", "t2", sent.append) is False
        assert sent == []
        assert marker.read_text() == "first\n"
    else:
        assert checkout_notice(marker, ["a", "b"], "0123456789abcdef", "fatal: index.lock exists\nretry",
                               "t1", sent.append) is True
        assert len(sent) == 1
        for token in ("a, b", "0123456789", "index.lock", "Nothing landed", "stays queued"):
            assert token in sent[0]
        assert "not queued" not in sent[0]
        assert json.loads(marker.read_text()) == {"time": "t1", "commit": "0123456789abcdef", "wos": ["a", "b"],
                                                  "error": "fatal: index.lock exists\nretry"}
