# codechi:test zut
import pytest

from dan.model.drop_free_openers import drop_free_openers


@pytest.mark.parametrize("text, expected", [
    pytest.param("https://h/~/user:pw here", "https://h/~/ here", id="tilde-mark-segment"),
    pytest.param("https://h/../user:pw here", "https://h/../ here", id="dot-dot-mark-segment"),
    pytest.param("https://h/user:pw#x here", "https://h/ here", id="fragment-ends-segment"),
    pytest.param("https://h/x/user:pw here", "https://h/x/user:pw here", id="deeper-segment-kept"),
    pytest.param("user:pw. https://h/x", "https://h/x", id="trailing-period-run-dropped"),
    pytest.param("failed user:pw https://h/x then x@y", "failed user:pw https://h/x then x@y",
                 id="at-after-colon-kept"),
    pytest.param("failed user:pw(https://h/x here", "failed (https://h/x here", id="password-stuck-to-paren-url"),
    pytest.param('failed user:pw"https://h/x" here', 'failed "https://h/x" here', id="password-stuck-to-quoted-url"),
    pytest.param("failed user:pw,https://h/x here", "failed https://h/x here", id="password-stuck-by-comma-to-url"),
    pytest.param("failed user:pw`https://h/x` here", "failed `https://h/x` here", id="password-stuck-to-backtick-url"),
    pytest.param("failed user:pw `https://h/x` here", "failed `https://h/x` here", id="password-before-backtick-url"),
    pytest.param("failed user:p://x https://h/y here", "failed https://h/y here", id="password-holding-scheme-mark"),
    pytest.param("failed https://h/user:/secret here", "failed https://h/ here", id="segment-slash-led-password"),
    pytest.param("failed git@host:o/r.git https://h/x here", "failed git@host:o/r.git https://h/x here",
                 id="scp-remote-before-url-kept"),
    pytest.param("failed (https://h/user:pw) here", "failed (https://h/) here", id="segment-closing-paren-kept"),
    pytest.param("failed https://h/user:pw, here", "failed https://h/, here", id="segment-trailing-comma-kept"),
    pytest.param("failed https://h/./user:pw https://k/y mail bob@x here",
                 "failed https://h/./ https://k/y mail bob@x here", id="segment-at-past-next-url-dropped"),
    pytest.param("failed https://h/user:pw,https://k/x end", "failed https://h/,https://k/x end",
                 id="segment-drop-stops-at-next-url"),
    pytest.param("https://h/us@er:pw here", "https://h/ here", id="segment-colon-after-at"),
    pytest.param("at 12:30:05 https://h/x", "at 12:30:05 https://h/x", id="digits-and-colons-before-url-kept"),
    pytest.param("get https://h/https://k/r here", "get https://h/https://k/r here", id="url-in-first-segment-kept"),
    pytest.param("failed user:PWD9( https://h/x here", "failed https://h/x here", id="password-ending-open-paren"),
    pytest.param("failed user:PWD9< https://h/x here", "failed https://h/x here", id="password-ending-open-angle"),
    pytest.param("failed user:PWD9' https://h/x here", "failed https://h/x here", id="password-ending-single-quote"),
    pytest.param("failed user:PWD9` https://h/x here", "failed https://h/x here", id="password-ending-backtick"),
    pytest.param('failed user:PWD9" https://h/x here', "failed https://h/x here", id="password-ending-double-quote"),
    pytest.param("failed a@b:PWD9 https://h/x here", "failed https://h/x here", id="at-user-before-url-dropped"),
    pytest.param("failed https://h/user@mail.example.com:PWD9 here", "failed https://h/ here",
                 id="segment-colon-after-dotted-at-user"),
    pytest.param("failed git@host:repo https://h/x here", "failed https://h/x here", id="scp-bare-repo-dropped"),
    pytest.param("failed git@host:o https://h/x here", "failed https://h/x here", id="scp-single-char-repo-dropped"),
    pytest.param("https://h/r,us@er:pw here", "https://h/r,us@er:pw here", id="segment-comma-before-at-kept"),
    pytest.param("https://h/r;us@er:pw here", "https://h/r;us@er:pw here", id="segment-semicolon-before-at-kept"),
    pytest.param("https://h/r|us@er:pw here", "https://h/r|us@er:pw here", id="segment-bar-before-at-kept"),
    pytest.param("failed https://h/user:pw. here", "failed https://h/. here", id="segment-trailing-period-kept"),
    pytest.param("at 12:30( https://h/x", "at 12:30( https://h/x", id="digits-before-open-paren-kept"),
    pytest.param("failed https://h/user:8080 here", "failed https://h/user:8080 here", id="digit-segment-kept"),
    pytest.param("failed https://h/user:p w here", "failed https://h/ w here", id="segment-spaced-password-residue"),])
def test_drop_free_openers(text, expected):
    assert drop_free_openers(text) == expected
