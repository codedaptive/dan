"""States of a helper, read from its transcript and session records."""

import pytest


@pytest.mark.parametrize("case,kind,since,tokens", [
    ("handback", "handed back", "2026-01-01T00:00:01.000Z", ()),
    ("answer", "handed back", "2026-01-01T00:00:03.000Z", ()),
    ("prompt-text", "quiet", "2026-01-01T00:00:01.000Z", ("user",)),
    ("retry", "retry wait", "2026-01-01T00:00:03.000Z", ("api-request",)),
    ("command", "blocked", "2026-01-01T00:00:01.000Z", ("echo hello",)),
    ("ticket", "blocked", "2026-01-01T00:00:01.000Z", ("zone-tool job wait", "20261202-150344-abcdef")),
    ("child-retry", "blocked", "2026-01-01T00:00:01.000Z", ("child456", "retry wait")),
    ("child-answer", "blocked", "2026-01-01T00:00:03.000Z", ("child456", "blocked")),
    ("background", "blocked", "2026-01-01T00:00:03.000Z", ("make test", "20261202-150344-abcdef")),
    ("background-completed", "handed back", "2026-01-01T00:00:03.000Z", ()),
    ("background-notice", "handed back", "2026-01-01T00:00:03.000Z", ()),
    ("interrupt-list", "dead", "2026-01-01T00:00:02.000Z", ("interrupted",)),
    ("interrupt-text", "dead", "2026-01-01T00:00:02.000Z", ("interrupted",)),
    ("taskstop", "dead", "2026-01-01T00:00:01.000Z", ("TaskStop",)),
    ("taskstop-other", "blocked", "2026-01-01T00:00:01.000Z", ("echo hello",)),
    ("finished", "dead", "2026-01-01T00:00:01.000Z", ("finished",)),
    ("finished-handback", "handed back", "2026-01-01T00:00:01.000Z", ()),
    ("startup", "dead", "2026-01-01T00:00:01.000Z", ("session",)),
    ("resume", "dead", "2026-01-01T00:00:01.000Z", ("session",)),
    ("compact", "quiet", "2026-01-01T00:00:01.000Z", ("user",)),
    ("quiet", "quiet", "2026-01-01T00:00:02.000Z", ("user",)),
], ids=["handback", "answer", "prompt-text", "retry", "command", "ticket", "child-retry", "child-answer",
        "background", "background-completed", "background-notice", "interrupt-list", "interrupt-text", "taskstop", "taskstop-other",
        "finished", "finished-handback", "startup", "resume", "compact", "quiet"])
def test_helper_state(watch_transcript, monkeypatch, tmp_path, case, kind, since, tokens):
    monkeypatch.setenv("CODETEAM_HOME", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    path = watch_transcript.build(case)
    actual_kind, what, actual_since = watch_transcript.load().helper_state(path)
    assert actual_kind == kind
    assert actual_since == since
    for token in tokens:
        assert token in what
    if kind == "dead":
        assert what.startswith(tokens[0])
