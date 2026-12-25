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
    pytest.param("see https://user:tok@h/x,https://tok@h2/y end", "see https://h/x,https://h2/y end",
                 id="urls-joined-by-comma"),
    pytest.param("scp user:p@ss@host:o/r.git here", "scp user@host:o/r.git here", id="scp-at-in-password"),
    pytest.param("failed user:p/ss@host:o/r.git here", "failed user@host:o/r.git here", id="scp-slash-in-password"),
    pytest.param("failed https://user:p/ss@h/r here", "failed https://h/r here", id="https-slash-in-password"),
    pytest.param("Error:user:pw@host:o", "Error@host:o", id="scp-after-word-colon"),
    pytest.param("failed a/user:pw@host:o/r.git here", "failed a/user@host:o/r.git here", id="scp-after-slash"),
    pytest.param("failed https://user:tok@h/x?access_token=tok. here", "failed https://h/x. here",
                 id="query-then-period"),
    pytest.param("failed user:pa:ss@host:o/r.git here", "failed user@host:o/r.git here", id="scp-colon-in-password"),
    pytest.param("see https://h/r,user:pw@host:o/r.git end", "see https://h/r,user@host:o/r.git end",
                 id="url-then-comma-scp"),
    pytest.param("x https://h/r;user:pw@host:o/r.git y", "x https://h/r;user@host:o/r.git y",
                 id="url-then-semicolon-scp"),
    pytest.param("x https://h/r|user:pw@host:o y", "x https://h/r|user@host:o y", id="url-then-bar-scp"),
    pytest.param("a https://user:pa?ss@host b", "a https://host b", id="query-mark-in-password-no-path"),
    pytest.param("+https://user:pw@h/x", "+https://h/x", id="plus-prefix-diff-line"),
    pytest.param("1https://user:pw@h/x", "1https://h/x", id="digit-prefix"),
    pytest.param("remote.https://h/x?access_token=tok", "remote.https://h/x", id="word-stuck-to-scheme-query"),
    pytest.param("a https://user:pa,b:ss@h:80/x b", "a https://h:80/x b", id="comma-colon-in-password"),
])
def test_text_without_credentials(text, expected):
    assert text_without_credentials(text) == expected
