# codechi:test zit
import json

import pytest

from dan.integration.checkout_notice import checkout_notice


@pytest.mark.parametrize("existing", [False, True], ids=["first-failure", "existing-marker"])
def test_checkout_notice(shared_files, tmp_path, existing):
    sent = []
    marker = tmp_path / "queue-batch-checkout.json"
    if existing:
        shared_files.write_text(marker, "first\n")
        assert checkout_notice(marker, ["a"], "c", "error", "t2", sent.append, files=shared_files) is False
        assert sent == []
        assert shared_files.read_text(marker) == "first\n"
    else:
        assert checkout_notice(marker, ["a", "b"], "0123456789abcdef", "fatal: index.lock exists\nretry",
                               "t1", sent.append, files=shared_files) is True
        assert len(sent) == 1
        for token in ("a, b", "0123456789", "index.lock", "Nothing landed", "stays queued"):
            assert token in sent[0]
        assert "not queued" not in sent[0]
        assert json.loads(shared_files.read_text(marker)) == {"time": "t1", "commit": "0123456789abcdef", "wos": ["a", "b"],
                                                  "error": "fatal: index.lock exists\nretry"}
