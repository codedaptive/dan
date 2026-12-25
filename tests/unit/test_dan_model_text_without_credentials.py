# codechi:test zut
import pytest

from dan.model.text_without_credentials import text_without_credentials


@pytest.mark.parametrize("text, expected", [
    pytest.param("fatal: unable to access https://user:tok@github.com/o/r.git?access_token=tok here",
                 "fatal: unable to access https://github.com/o/r.git here", id="https-mid-sentence"),
    pytest.param("first https://user:pw@host/a then http://tok@host/b",
                 "first https://host/a then http://host/b", id="two-urls"),
    pytest.param("failed ssh://user:pw@host/r here", "failed ssh://user@host/r here", id="ssh-password"),
    pytest.param("failed user:pw@host:o/r.git here", "failed user@host:o/r.git here", id="scp-password"),
    pytest.param("error: mail user@host at noon", "error: mail user@host at noon", id="no-url"),
    pytest.param("failed https://user:pw@host/r.", "failed https://host/r.", id="trailing-period"),
    pytest.param("failed https://user:pw@host/r, next", "failed https://host/r, next", id="trailing-comma"),
    pytest.param("failed (https://user:pw@host/r)", "failed (https://host/r)", id="closing-paren"),
    pytest.param("failed 'https://user:pw@host/r'", "failed 'https://host/r'", id="single-quoted"),
    pytest.param('failed "https://tok@host/r?access_token=tok"', 'failed "https://host/r"', id="double-quoted"),
    pytest.param("failed git@github.com:o/r.git here", "failed git@github.com:o/r.git here", id="scp-lone-user"),
    pytest.param("failed ftp://user:pw@host/r here", "failed ftp://host/r here", id="other-scheme"),
    pytest.param("failed https://user:pw@host/r#tok; next", "failed https://host/r; next", id="trailing-semicolon"),
])
def test_text_without_credentials(text, expected):
    assert text_without_credentials(text) == expected
