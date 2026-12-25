# codechi:test zut
import pytest

from dan.model.without_credentials import without_credentials


@pytest.mark.parametrize("remote, expected", [
    pytest.param("https://user:pw@github.com/o/r.git", "https://github.com/o/r.git", id="https-user-password"),
    pytest.param("https://tok@host/r", "https://host/r", id="https-token"),
    pytest.param("git@github.com:o/r.git", "git@github.com:o/r.git", id="scp-remote"),
    pytest.param("origin", "origin", id="remote-name"),
    pytest.param("https://host/r@x", "https://host/r@x", id="at-in-path"),
    pytest.param("https://tok:x-oauth-basic@github.com/o/r.git", "https://github.com/o/r.git",
                 id="https-token-oauth-basic"),
    pytest.param("https://x-access-token:tok@github.com/o/r.git", "https://github.com/o/r.git",
                 id="https-access-token"),
    pytest.param("http://user:pw@host/r", "http://host/r", id="http-user-password"),
    pytest.param("https://host/r?access_token=x", "https://host/r", id="https-query"),
    pytest.param("https://host/r#x", "https://host/r", id="https-fragment"),
    pytest.param("ssh://git@host/r", "ssh://git@host/r", id="ssh-lone-user"),
    pytest.param("ssh://user:pw@host/r", "ssh://user@host/r", id="ssh-password"),
    pytest.param("user:pw@host:o/r.git", "user@host:o/r.git", id="scp-password"),
    pytest.param("ftp://u:p@h/r", "ftp://h/r", id="other-scheme"),
    pytest.param("user:p/ss@host:o/r.git", "user@host:o/r.git", id="scp-slash-in-password"),
    pytest.param("user:p@ss@host:o/r.git", "user@host:o/r.git", id="scp-at-in-password"),
    pytest.param("https://user:p/ss@h/x", "https://h/x", id="https-slash-in-password"),
    pytest.param("ssh://user:p/ss@h/r", "ssh://user@h/r", id="ssh-slash-in-password"),
    pytest.param("https://h:8080/r@x", "https://h:8080/r@x", id="port-then-at-in-path"),
    pytest.param("ssh://h:22/r@x", "ssh://h:22/r@x", id="ssh-port-then-at-in-path"),
    pytest.param("https://user:12/ss@h/x", "https://h/x", id="digits-password-then-slash"),
    pytest.param("https://user:p@s/s@h/x", "https://h/x", id="at-and-slash-in-password"),
    pytest.param("https://user:pa?ss@host/x", "https://host/x", id="query-mark-in-password"),
    pytest.param("https://user:p@ss@host", "https://host", id="at-in-password-no-path"),
    pytest.param("https://user:pa?ss@host", "https://host", id="query-mark-in-password-no-path"),
    pytest.param("https://user:pa#ss@host", "https://host", id="hash-in-password-no-path"),
    pytest.param("ssh://user:p@ss@host", "ssh://user@host", id="ssh-at-in-password-no-path"),
    pytest.param("ssh://user:pa?ss@host", "ssh://user@host", id="ssh-query-mark-in-password-no-path"),
    pytest.param("https://h:8080/r@x/y", "https://x/y", id="port-then-at-then-path-over-scrubbed"),
    pytest.param("https://host:8080?x=a@b/c", "https://b/c", id="port-then-query-at-over-scrubbed"),
    pytest.param("https://user:pa/ss@h", "https://h", id="slash-in-password-no-path"),
])
def test_without_credentials(remote, expected):
    assert without_credentials(remote) == expected
