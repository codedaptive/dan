# codechi:test zut
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from moot_replies import BOTH, EMPTY, FULL_PAGE, OK, RETIRE, SEARCH, search
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.model.errors import NetworkError
from dan.model.moot_failure import MootFailure
from dan.runtime.doors.decide_entry import DecideEntry
from dan.runtime.doors.decide_md_store import MdDecideStore
from dan.runtime.doors.decide_moot_store import MootDecideStore
from dan.runtime.doors.decide_store_for import decide_store_for


ACTIVE = b'{"result":{"structuredContent":{"data":{"facts":[{"fact_id":"1","subject":"lanes","predicate":"decided","object":"old","state":"active"}]}}}}'
FILED = b'{"result":{"structuredContent":{"data":{"fact_id":"99999999-9999-4999-8999-999999999999","subject":"lanes","predicate":"decided","object":"cut"}}}}'
NEW = b'{"result":{"structuredContent":{"data":{"facts":[{"fact_id":"99999999-9999-4999-8999-999999999999","subject":"lanes","predicate":"decided","object":"cut","state":"active"}]}}}}'
FILE = ("moot_file_fact", {"subject": "lanes", "predicate": "decided", "object": "cut"})
READBACK = ("moot_fact_search", {"subject": "lanes", "predicate": "decided", "object": "cut", "limit": 100})
MIXED = json.dumps({"result": {"structuredContent": {"data": {"facts": [
    {"fact_id": "1", "subject": "lanes", "predicate": "decided", "object": "old", "state": "active"},
    {"fact_id": "2", "subject": "lanes", "predicate": "milestone status codeteam-jj", "object": "M1 open",
     "state": "active"},
    {"fact_id": "3", "subject": "lanes-extra", "predicate": "decided", "object": "other", "state": "active"},
]}}}}).encode()
MIXED_MILESTONE_FILED = json.dumps({"result": {"structuredContent": {"data": {
    "fact_id": "9", "subject": "lanes", "predicate": "milestone status codeteam-jj", "object": "M1 done"}}}}).encode()
MIXED_MILESTONE_NEW = json.dumps({"result": {"structuredContent": {"data": {"facts": [
    {"fact_id": "1", "subject": "lanes", "predicate": "decided", "object": "old", "state": "active"},
    {"fact_id": "2", "subject": "lanes", "predicate": "milestone status codeteam-jj", "object": "M1 open",
     "state": "active"},
    {"fact_id": "9", "subject": "lanes", "predicate": "milestone status codeteam-jj", "object": "M1 done",
     "state": "active"},
]}}}}).encode()
MIXED_DECISION_NEW = json.dumps({"result": {"structuredContent": {"data": {"facts": [
    {"fact_id": "1", "subject": "lanes", "predicate": "decided", "object": "old", "state": "active"},
    {"fact_id": "2", "subject": "lanes", "predicate": "milestone status codeteam-jj", "object": "M1 open",
     "state": "active"},
    {"fact_id": "3", "subject": "lanes-extra", "predicate": "decided", "object": "other", "state": "active"},
    {"fact_id": "99999999-9999-4999-8999-999999999999", "subject": "lanes", "predicate": "decided",
     "object": "cut", "state": "active"},
]}}}}).encode()


@pytest.mark.parametrize("entries, expected", [
    ([DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut runtime in two")],
     "| date | kind | team | subject | text |\n|---|---|---|---|---|\n"
     "| 2026-12-17 | decided | codeteam-jj | lanes | cut runtime in two |\n"),
    ([DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut runtime in two"),
      DecideEntry("2026-12-18", "decision needed", "team|one", "a|b", "first|second\nnext")],
     "| date | kind | team | subject | text |\n|---|---|---|---|---|\n"
     "| 2026-12-17 | decided | codeteam-jj | lanes | cut runtime in two |\n"
     "| 2026-12-18 | decision needed | team\\|one | a\\|b | first\\|second next |\n"),
], ids=["new", "append-escaped"])
def test_md_file(entries, expected):
    files = FakeFiles(Path("/memory"), clock=FakeClock())
    path = Path("/memory/nested/decisions.md")
    store = MdDecideStore(files, path)
    for entry in entries:
        assert store.file(entry) is True
    assert files.read_text(path) == expected


@pytest.mark.parametrize("content, subject, expected", [
    (None, "lanes", []),
    ("| date | kind | team | subject | text |\n|---|---|---|---|---|\n"
     "| 2026-12-17 | decided | codeteam-jj | lanes | first\\|second |\n"
     "| 2026-12-18 | decided | other | lanes-extra | ignore |\n"
     "| 2026-12-18 | milestone status | codeteam-jj | lanes | done |\n"
     "| 2026-12-19 | decision needed | team\\|one | lanes | next |\n",
     "lanes", [DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "first|second"),
               DecideEntry("2026-12-19", "decision needed", "team|one", "lanes", "next")]),
    ("| date | kind | team | subject | text |\n|---|---|---|---|---|\n"
     "| 2026-12-17 | decided | codeteam-jj | a\\|b | text |\n",
     "a|b", [DecideEntry("2026-12-17", "decided", "codeteam-jj", "a|b", "text")]),
], ids=["missing", "filter-order", "escaped-subject"])
def test_md_entries(content, subject, expected):
    files = FakeFiles(Path("/memory"), clock=FakeClock())
    path = Path("/memory/decisions.md")
    if content is not None:
        files.write_text(path, content)
    assert MdDecideStore(files, path).entries(subject) == expected



def test_decide_store_for_selects_moot():
    home = Path("/memory")
    clock = FakeClock()
    files = FakeFiles(home / ".claude" / "plugins", clock=clock)
    files.write_text(home / ".claude" / "plugins" / "installed_plugins.json", '{"plugins":{"mootx01@x":{}}}')
    net = object()
    call = lambda net, tool, arguments: None
    session = SimpleNamespace(
        ports=SimpleNamespace(files=files, clock=clock, moot_call=call),
        expand=lambda value: str(home),
        net=net,
    )
    product = object()
    team = SimpleNamespace(product=product, home=Path("/team"))

    store = decide_store_for(session, team)

    assert isinstance(store, MootDecideStore)
    assert store.net is net
    assert store.team is product
    assert store.call is call
    assert store.clock is clock


@pytest.mark.parametrize("entry, response, expected, calls, deadline", [
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut runtime in two"),
     [(b'{"result":{"structuredContent":{"data":{"facts":['
     b'{"fact_id":"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa","subject":"lanes",'
     b'"predicate":"decided","state":"active"},'
     b'{"fact_id":"bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb","subject":"lanes",'
     b'"predicate":"owner","state":"active"},'
     b'{"fact_id":"dddddddd-dddd-4ddd-8ddd-dddddddddddd","subject":"lanes",'
     b'"predicate":"decided","state":"retired"},'
     b'{"fact_id":"eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee","subject":"lanes-extra",'
     b'"predicate":"decided","state":"active"},'
     b'{"fact_id":"ffffffff-ffff-4fff-8fff-ffffffffffff","subject":"lanes",'
     b'"predicate":"milestone status other-team","state":"active"},'
     b'{"fact_id":"cccccccc-cccc-4ccc-8ccc-cccccccccccc","subject":"lanes",'
     b'"predicate":"decision needed","state":"active"}]}}}}', 0),
      (FILED.replace(b'"cut"', b'"cut runtime in two"'), 0),
      (NEW.replace(b'"cut"', b'"cut runtime in two"'), 0), (OK, 0), (OK, 0)], True,
     [("moot_fact_search", {"subject": "lanes", "limit": 100}),
      ("moot_file_fact", {"subject": "lanes", "predicate": "decided", "object": "cut runtime in two"}),
      ("moot_fact_search", {"subject": "lanes", "predicate": "decided", "object": "cut runtime in two", "limit": 100}),
      ("moot_retire_fact", {"fact_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "reason": "superseded"}),
      ("moot_retire_fact", {"fact_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc", "reason": "superseded"})], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut runtime in two"),
     [(search(), 0), (FILED.replace(b'"cut"', b'"cut runtime in two"'), 0),
      (search({"fact_id": "99999999-9999-4999-8999-999999999999", "subject": "lanes", "predicate": "decided", "object": "cut runtime in two", "state": "active"}), 0)], True,
     [("moot_fact_search", {"subject": "lanes", "limit": 100}),
      ("moot_file_fact", {"subject": "lanes", "predicate": "decided", "object": "cut runtime in two"}),
      ("moot_fact_search", {"subject": "lanes", "predicate": "decided", "object": "cut runtime in two", "limit": 100})], 10),
    (DecideEntry("2026-12-17", "milestone status", "codeteam-jj", "M1", "done"),
     [(b'{"result":{"structuredContent":{"data":{"facts":['
     b'{"fact_id":"11111111-1111-4111-8111-111111111111","subject":"M1",'
     b'"predicate":"milestone status codeteam-jj","state":"active"}]}}}}', 0),
      (FILED.replace(b'lanes', b'M1').replace(b'decided', b'milestone status codeteam-jj').replace(b'cut', b'done'), 0),
      (NEW.replace(b'lanes', b'M1').replace(b'decided', b'milestone status codeteam-jj').replace(b'cut', b'done'), 0), (OK, 0)], True,
     [("moot_fact_search", {"subject": "M1", "predicate": "milestone status codeteam-jj", "limit": 100}),
      ("moot_file_fact", {"subject": "M1", "predicate": "milestone status codeteam-jj", "object": "done"}),
      ("moot_fact_search", {"subject": "M1", "predicate": "milestone status codeteam-jj", "object": "done", "limit": 100}),
      ("moot_retire_fact", {"fact_id": "11111111-1111-4111-8111-111111111111", "reason": "superseded"})], 10),
    (DecideEntry("2026-12-17", "milestone status", "codeteam-jj", "M1", "done"),
     [(search(), 0),
      (FILED.replace(b'lanes', b'M1').replace(b'decided', b'milestone status codeteam-jj').replace(b'cut', b'done'), 0),
      (NEW.replace(b'lanes', b'M1').replace(b'decided', b'milestone status codeteam-jj').replace(b'cut', b'done'), 0)], True,
     [("moot_fact_search", {"subject": "M1", "predicate": "milestone status codeteam-jj", "limit": 100}),
      ("moot_file_fact", {"subject": "M1", "predicate": "milestone status codeteam-jj", "object": "done"}),
      ("moot_fact_search", {"subject": "M1", "predicate": "milestone status codeteam-jj", "object": "done", "limit": 100})], 10),
    (DecideEntry("2026-12-17", "milestone status", "codeteam-jj", "M1", "done"),
     [(EMPTY, 61)], MootFailure("search: timed out", kind="timeout", caller="search"),
     [("moot_fact_search", {"subject": "M1", "predicate": "milestone status codeteam-jj", "limit": 100})], 10),
    (DecideEntry("2026-12-17", "milestone status", "codeteam-jj", "M1", "done"),
     [(EMPTY, 0),
      (FILED.replace(b'lanes', b'M1').replace(b'decided', b'milestone status codeteam-jj').replace(b'cut', b'done'), 0),
      (EMPTY, 61)],
     MootFailure("filed fact 99999999-9999-4999-8999-999999999999; the outcome is unknown: read-back: timed out",
                 kind="timeout", caller="read-back"),
     [("moot_fact_search", {"subject": "M1", "predicate": "milestone status codeteam-jj", "limit": 100}),
      ("moot_file_fact", {"subject": "M1", "predicate": "milestone status codeteam-jj", "object": "done"}),
      ("moot_fact_search", {"subject": "M1", "predicate": "milestone status codeteam-jj", "object": "done", "limit": 100})], 10),
    (DecideEntry("2026-12-17", "decision needed", "codeteam-jj", "lanes", "choose"),
     b'{"result":{"isError":true}}', MootFailure("search: tool error"), [SEARCH], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     FULL_PAGE, "search: full page; facts were not read in full", [SEARCH], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 20), (FILED, 30), (NEW, 30), (OK, 30)], True,
     [SEARCH, FILE, READBACK, RETIRE], 60),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 0), (OK, 61), (NEW, 0), (OK, 0)], True,
     [SEARCH, FILE, READBACK, RETIRE], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 0), (OK, 61), (ACTIVE, 0)],
     MootFailure("file: timed out (timeout); the outcome is unknown: read-back: fact not found",
                 kind="timeout", caller="file"),
     [SEARCH, FILE, READBACK], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 0), (OK, 61), (ACTIVE, 61)],
     MootFailure("file: timed out (timeout); the outcome is unknown: read-back: timed out",
                 kind="timeout", caller="read-back"), [SEARCH, FILE, READBACK], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 0), (OK, 61), (search(), 0)],
     MootFailure("file: timed out (timeout); the outcome is unknown: read-back: fact not found",
                 kind="timeout", caller="file"), [SEARCH, FILE, READBACK], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 0), (b'{"result":{"isError":true,"content":[{"text":"fact store is read-only"}]}}', 0), (ACTIVE, 0)],
     MootFailure("file: fact store is read-only", kind="error", caller="file"), [SEARCH, FILE, READBACK], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(OK, 0)], MootFailure("search: no facts in reply", kind="missing-data"), [SEARCH], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 0), (FILED, 0), (OK, 61)],
     MootFailure("filed fact 99999999-9999-4999-8999-999999999999; the outcome is unknown: read-back: timed out",
                 kind="timeout", caller="read-back"),
     [SEARCH, FILE, READBACK], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 0), (FILED, 0), (ACTIVE, 0)],
     MootFailure("read-back: filed fact 99999999-9999-4999-8999-999999999999 not shown by search; the outcome is unknown", caller="read-back"),
     [SEARCH, FILE, READBACK], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 3), (FILED, 0), (NEW, 0), (OK, 0)], True, [SEARCH, FILE, READBACK, RETIRE], 12),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 1), (FILED, 0), (NEW, 0), (OK, 0)], True, [SEARCH, FILE, READBACK, RETIRE], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(EMPTY, 61)], MootFailure("search: timed out", kind="timeout", caller="search"), [SEARCH], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(NetworkError("Connection refused"), 0)], MootFailure("search: Connection refused"), [SEARCH], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(b'{"result":{}}', 0)], MootFailure("search: no structuredContent", kind="missing-data", caller="search"),
     [SEARCH], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 0), (FILED, 0), (None, 0)],
     MootFailure("filed fact 99999999-9999-4999-8999-999999999999; the outcome is unknown: read-back: HTTP Error 404",
                 kind="error", caller="read-back"),
     [SEARCH, FILE, READBACK], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 0), (FILED, 0), (NEW, 0), (OK, 61), (BOTH, 61)],
     ("retire: timed out (timeout); the outcome is unknown: read-back: timed out", True),
     [SEARCH, FILE, READBACK, RETIRE, ("moot_fact_timeline", {"subject": "lanes", "predicate": "decided"})], 10),
    (DecideEntry("2026-12-17", "milestone status", "codeteam-jj", "lanes", "M1 done"),
     [(MIXED, 0), (MIXED_MILESTONE_FILED, 0), (MIXED_MILESTONE_NEW, 0), (OK, 0), (OK, 0)], True,
     [("moot_fact_search", {"subject": "lanes", "predicate": "milestone status codeteam-jj", "limit": 100}),
      ("moot_file_fact", {"subject": "lanes", "predicate": "milestone status codeteam-jj", "object": "M1 done"}),
      ("moot_fact_search", {"subject": "lanes", "predicate": "milestone status codeteam-jj", "object": "M1 done", "limit": 100}),
      ("moot_retire_fact", {"fact_id": "2", "reason": "superseded"})], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(MIXED, 0), (FILED, 0), (MIXED_DECISION_NEW, 0), (OK, 0), (OK, 0)], True,
     [SEARCH, FILE, READBACK, RETIRE], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(BOTH, 0), (OK, 0)], True, [SEARCH, RETIRE], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 0), (FILED, 0), (FULL_PAGE, 0)],
     MootFailure("read-back: full page; filed fact 99999999-9999-4999-8999-999999999999 not shown by search; the outcome is unknown", caller="read-back"),
     [SEARCH, FILE, READBACK], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 0), (NetworkError("Connection refused"), 0), (EMPTY, 0)],
     MootFailure("file: Connection refused (error); the outcome is unknown: read-back: fact not found", kind="error", caller="file"),
     [SEARCH, FILE, READBACK], 10),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(b'{"result":{"structuredContent":{"meta":null,"data":{"facts":[]}}}}', 0)],
     MootFailure("search: meta is null", kind="missing-data", caller="search"), [SEARCH], 10),
], ids=["retires-older", "new-subject", "milestone", "milestone-first-filing", "milestone-search-timeout",
        "milestone-readback-timeout", "failure", "full-page", "slow-calls",
        "slow-filing-landed", "filing-fails-keeps-old", "file-timeout-readback-timeout",
        "file-timeout-readback-live", "file-error-no-retry", "search-no-facts", "readback-timeout", "readback-missing",
        "deadline-measured", "deadline-floor", "search-timeout", "search-refused", "search-missing-data",
        "readback-http", "retire-readback-fault", "milestone-keeps-decision", "decision-keeps-others", "rerun-identical",
        "readback-full-page", "file-refused", "search-meta-null"])
def test_moot_file(entry, response, expected, calls, deadline, moot_script):
    net, call = moot_script(response)
    callers = []
    def recording_call(net, tool, arguments, *, timeout, caller=None):
        callers.append(caller)
        return call(net, tool, arguments, timeout=timeout, caller=caller)

    result = MootDecideStore(net, "codeteam-jj", recording_call, net.clock).file(entry)
    if isinstance(expected, str):
        assert isinstance(result, MootFailure)
        assert result.text == expected
    elif isinstance(expected, tuple):
        assert (getattr(result, "text", None), getattr(result, "filed", False)) == expected
    elif isinstance(expected, MootFailure):
        assert isinstance(result, MootFailure)
        assert (result.text, result.kind) == (expected.text, expected.kind)
        if expected.caller is not None:
            assert result.caller == expected.caller
    else:
        assert result == expected
    assert len(net.requests) == len(calls)
    assert callers == ["search" if index == 0 else {"moot_file_fact": "file", "moot_fact_search": "read-back",
                                                    "moot_retire_fact": "retire", "moot_fact_timeline": "read-back"}[item[0]]
                       for index, item in enumerate(calls)]
    for index, ((method, url, body, headers, timeout), call) in enumerate(zip(net.requests, calls)):
        assert (method, url) == ("POST", "http://127.0.0.1:4242")
        assert timeout == (60 if index == 0 else deadline)
        assert json.loads(body)["params"] == {"name": call[0], "arguments": call[1]}


def test_moot_file_empty_failure_text(moot_script):
    net, _ = moot_script(EMPTY)
    store = MootDecideStore(net, "codeteam-jj", lambda net, tool, arguments, *, timeout, caller=None: MootFailure(""), net.clock)
    result = store.file(DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"))
    assert result == MootFailure("search: no answer")
