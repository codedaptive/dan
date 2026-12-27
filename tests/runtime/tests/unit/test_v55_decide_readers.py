# codechi:test zut
import json
from pathlib import Path

import pytest

from moot_replies import EMPTY, FULL_PAGE, OK, search, timeline
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.model.moot_failure import MootFailure
from dan.runtime.doors.decide_entry import DecideEntry
from dan.runtime.doors.decide_md_store import MdDecideStore
from dan.runtime.doors.decide_moot_store import MootDecideStore


@pytest.mark.parametrize("content, expected", [
    (None, None),
    ("| date | kind | team | subject | text |\n|---|---|---|---|---|\n"
     "| 2026-12-16 | milestone status | codeteam-jj | codeteam-jj | M1 open |\n"
     "| 2026-12-17 | milestone status | codeteam-jj | other | ignore |\n"
     "| 2026-12-18 | milestone status | codeteam-jj | codeteam-jj | M1 done |\n"
     "| 2026-12-19 | decided | codeteam-jj | codeteam-jj | ignore |\n",
     DecideEntry("2026-12-18", "milestone status", "codeteam-jj", "codeteam-jj", "M1 done")),
], ids=["missing", "last-matching"])
def test_md_milestone(content, expected):
    files = FakeFiles(Path("/memory"), clock=FakeClock())
    path = Path("/memory/decisions.md")
    if content is not None:
        files.write_text(path, content)
    assert MdDecideStore(files, path).milestone("codeteam-jj") == expected


@pytest.mark.parametrize("case, expected", [
    ("replaced", DecideEntry("2026-12-17", "milestone status", "codeteam-jj", "codeteam-jj", "M1 done")),
    ("incomplete-search", "search: full page"),
    ("retire-timeout", DecideEntry("2026-12-17", "milestone status", "codeteam-jj", "codeteam-jj", "M1 done")),
    ("hand-form", DecideEntry("2026-12-17", "milestone status", "codeteam-jj", "codeteam-jj", "M1 done")),
    ("hand-form-only", None),
    ("scoped-non-milestone", None),
    ("reader-timeout", "search: timed out"),
], ids=["replaced", "incomplete-search", "retire-timeout", "hand-form", "hand-form-only", "scoped-non-milestone", "reader-timeout"])
def test_moot_milestone_round_trip(case, expected, moot_script):
    old = {"fact_id": "1", "subject": "codeteam-jj", "predicate": "milestone status codeteam-jj",
           "object": "M1 open", "state": "active", "event_time": "2026-12-16T00:00:00Z"}
    new = {"fact_id": "2", "subject": "codeteam-jj", "predicate": "milestone status codeteam-jj",
           "object": "M1 done", "state": "active", "event_time": "2026-12-17T00:00:00Z"}
    hand = {"fact_id": "3", "subject": "milestone status codeteam-jj", "predicate": "milestone status codeteam-jj",
            "object": "wrong", "state": "active", "event_time": "2026-12-19T00:00:00Z"}
    def facts(items):
        return search(*items)

    filed = json.dumps({"result": {"structuredContent": {"data": {"fact_id": "2"}}}}).encode()
    reader = {
        "replaced": (facts([dict(old, state="retired"), new]), 0),
        "incomplete-search": (FULL_PAGE, 0),
        "retire-timeout": (facts([new, old]), 0),
        "hand-form": (facts([new, hand]), 0),
        "hand-form-only": (facts([hand]), 0),
        "scoped-non-milestone": (facts([{"fact_id": "4", "subject": "codeteam-jj", "predicate": "decided",
                                         "object": "unrelated", "state": "active"}]), 0),
        "reader-timeout": (EMPTY, 61),
    }[case]
    answers = [(facts([old]), 0), (filed, 0), (facts([old, new]), 0), (OK, 61 if case == "retire-timeout" else 0)]
    if case == "retire-timeout":
        answers.extend([(timeline(old, new), 0), (OK, 0)])
    answers.append(reader)
    net, call = moot_script(answers)
    store = MootDecideStore(net, "codeteam-jj", call, net.clock)
    written = store.file(DecideEntry("2026-12-17", "milestone status", "codeteam-jj", "codeteam-jj", "M1 done"))
    assert written is True
    result = store.milestone("codeteam-jj")
    if isinstance(expected, str):
        assert isinstance(result, MootFailure)
        assert result.text.startswith(expected)
        if case == "reader-timeout":
            assert (result.kind, result.caller) == ("timeout", "search")
    else:
        assert result == expected
    method, url, body, headers, timeout = net.requests[-1]
    assert (method, url, timeout) == ("POST", "http://127.0.0.1:4242", 60)
    assert json.loads(body)["params"] == {
        "name": "moot_fact_search", "arguments": {"subject": "codeteam-jj", "predicate": "milestone status codeteam-jj",
                                                   "limit": 100}}
    assert json.loads(net.requests[2][2])["params"] == {
        "name": "moot_fact_search", "arguments": {"subject": "codeteam-jj", "predicate": "milestone status codeteam-jj",
                                                   "object": "M1 done", "limit": 100}}
    assert len(net.requests) == (7 if case == "retire-timeout" else 5)


@pytest.mark.parametrize("response, expected", [
    (b'{"result":{"structuredContent":{"data":{"facts":['
     b'{"fact_id":"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa","subject":"lanes",'
     b'"predicate":"decided","object":"cut","state":"active","event_time":"2026-12-17T21:06:34Z"},'
     b'{"fact_id":"bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb","subject":"lanes",'
     b'"predicate":"milestone status codeteam-jj","object":"done","state":"active",'
     b'"event_time":"2026-12-18T00:00:00Z"},'
     b'{"fact_id":"cccccccc-cccc-4ccc-8ccc-cccccccccccc","subject":"lanes",'
     b'"predicate":"decision needed","object":"choose","state":"active",'
     b'"event_time":"2026-12-19T01:02:03Z"},'
     b'{"fact_id":"dddddddd-dddd-4ddd-8ddd-dddddddddddd","subject":"lanes",'
     b'"predicate":"decided","object":"old","state":"retired","event_time":"2026-12-16T00:00:00Z"}]}}}}',
     [DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
      DecideEntry("2026-12-19", "decision needed", "codeteam-jj", "lanes", "choose")]),
    (b'{"result":{"isError":true}}', MootFailure("search: tool error")),
    (None, MootFailure("search: HTTP Error 404")),
    (FULL_PAGE, MootFailure("search: full page; facts were not read in full")),
    (b'{"result":{}}', MootFailure("search: no structuredContent", kind="missing-data")),
    (OK, MootFailure("search: no facts in reply", kind="missing-data")),
    (b'{"result":{"structuredContent":{"data":null}}}', MootFailure("search: no facts in reply", kind="missing-data")),
    (search({"fact_id": "1", "subject": "lanes", "predicate": "decided", "object": "cut", "state": "active",
             "event_time": "2026-12-17T21:06:34Z"}),
     [DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut")]),
    (b'{"result":{"structuredContent":{"meta":null,"data":{"facts":[]}}}}',
     MootFailure("search: meta is null", kind="missing-data", caller="search")),
], ids=["facts", "tool-error", "no-route", "full-page", "missing-data", "no-facts", "data-null", "live", "search-meta-null"])
def test_moot_entries(response, expected, moot_script):
    net, call = moot_script(response)
    result = MootDecideStore(net, "codeteam-jj", call, net.clock).entries("lanes")
    if isinstance(expected, MootFailure):
        assert isinstance(result, MootFailure)
        assert (result.text, result.kind) == (expected.text, expected.kind)
        if expected.caller is not None:
            assert result.caller == expected.caller
    else:
        assert result == expected
    assert len(net.requests) == 1
    method, url, _, headers, timeout = net.requests[0]
    assert (method, url) == ("POST", "http://127.0.0.1:4242")
    assert timeout == 60
