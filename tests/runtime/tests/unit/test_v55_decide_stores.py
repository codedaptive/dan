# codechi:test zut
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.runtime.doors.decide_entry import DecideEntry
from dan.runtime.doors.decide_md_store import MdDecideStore
from dan.runtime.doors.decide_moot_store import MootDecideStore
from dan.runtime.doors.decide_store_for import decide_store_for


EMPTY = b'{"result":{"structuredContent":{"data":{"facts":[]}}}}'
OK = b'{"result":{"structuredContent":{"data":{}}}}'
ACTIVE = b'{"result":{"structuredContent":{"data":{"facts":[{"fact_id":"1","subject":"lanes","predicate":"decided","object":"old","state":"active"}]}}}}'
BOTH = b'{"result":{"structuredContent":{"data":{"facts":[{"fact_id":"1","subject":"lanes","predicate":"decided","object":"old","state":"active"},{"fact_id":"2","subject":"lanes","predicate":"decided","object":"cut","state":"active"}]}}}}'
FILED = b'{"result":{"structuredContent":{"data":{"fact_id":"99999999-9999-4999-8999-999999999999","subject":"lanes","predicate":"decided","object":"cut"}}}}'
NEW = b'{"result":{"structuredContent":{"data":{"facts":[{"fact_id":"99999999-9999-4999-8999-999999999999","subject":"lanes","predicate":"decided","object":"cut","state":"active"}]}}}}'
SEARCH = ("moot_fact_search", {"subject": "lanes", "limit": 100})
FILE = ("moot_file_fact", {"subject": "lanes", "predicate": "decided", "object": "cut"})
RETIRE = ("moot_retire_fact", {"fact_id": "1", "reason": "superseded"})
FULL_PAGE = json.dumps({"result": {"structuredContent": {"data": {"facts": [
    {"fact_id": str(day), "subject": "lanes", "predicate": "decided", "object": f"day {day}", "state": "active",
     "event_time": f"2026-{1 + day // 28:02d}-{1 + day % 28:02d}T00:00:00Z"}
    for day in range(100)
]}}}}).encode()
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
    files = FakeFiles(home / ".claude" / "plugins", clock=FakeClock())
    files.write_text(home / ".claude" / "plugins" / "installed_plugins.json", '{"plugins":{"mootx01@x":{}}}')
    net = object()
    call = lambda net, tool, arguments: None
    session = SimpleNamespace(
        ports=SimpleNamespace(files=files),
        expand=lambda value: str(home),
        net=net,
        moot_call=call,
    )
    product = object()
    team = SimpleNamespace(product=product, home=Path("/team"))

    store = decide_store_for(session, team)

    assert isinstance(store, MootDecideStore)
    assert store.net is net
    assert store.team is product
    assert store.call is call


@pytest.mark.parametrize("entry, response, expected, calls", [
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
      ("moot_fact_search", {"subject": "lanes", "limit": 100}),
      ("moot_retire_fact", {"fact_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "reason": "superseded"}),
      ("moot_retire_fact", {"fact_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc", "reason": "superseded"})]),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut runtime in two"),
     [(EMPTY, 0), (FILED.replace(b'"cut"', b'"cut runtime in two"'), 0),
      (NEW.replace(b'"cut"', b'"cut runtime in two"'), 0)], True,
     [("moot_fact_search", {"subject": "lanes", "limit": 100}),
      ("moot_file_fact", {"subject": "lanes", "predicate": "decided", "object": "cut runtime in two"}),
      ("moot_fact_search", {"subject": "lanes", "limit": 100})]),
    (DecideEntry("2026-12-17", "milestone status", "codeteam-jj", "M1", "done"),
     [(b'{"result":{"structuredContent":{"data":{"facts":['
     b'{"fact_id":"11111111-1111-4111-8111-111111111111","subject":"M1",'
     b'"predicate":"milestone status codeteam-jj","state":"active"}]}}}}', 0),
      (FILED.replace(b'lanes', b'M1').replace(b'decided', b'milestone status codeteam-jj').replace(b'cut', b'done'), 0),
      (NEW.replace(b'lanes', b'M1').replace(b'decided', b'milestone status codeteam-jj').replace(b'cut', b'done'), 0), (OK, 0)], True,
     [("moot_fact_search", {"subject": "M1", "limit": 100}),
      ("moot_file_fact", {"subject": "M1", "predicate": "milestone status codeteam-jj", "object": "done"}),
      ("moot_fact_search", {"subject": "M1", "limit": 100}),
      ("moot_retire_fact", {"fact_id": "11111111-1111-4111-8111-111111111111", "reason": "superseded"})]),
    (DecideEntry("2026-12-17", "decision needed", "codeteam-jj", "lanes", "choose"),
     b'{"result":{"isError":true}}', "search: no answer",
     [("moot_fact_search", {"subject": "lanes", "limit": 100})]),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 0), (FILED, 0), (NEW, 0), (OK, 61)], "retire: no answer",
     [SEARCH, FILE, SEARCH, RETIRE]),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     FULL_PAGE, "search: full page; facts were not read in full", [SEARCH]),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 0), (OK, 61), (NEW, 0), (OK, 0)], True,
     [SEARCH, FILE, SEARCH, RETIRE]),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 0), (OK, 61), (ACTIVE, 0)], "file: no answer",
     [SEARCH, FILE, SEARCH]),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 0), (FILED, 0), (OK, 61)], "read-back: no answer",
     [SEARCH, FILE, SEARCH]),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(ACTIVE, 0), (FILED, 0), (ACTIVE, 0)],
     "read-back: filed fact 99999999-9999-4999-8999-999999999999 is not active",
     [SEARCH, FILE, SEARCH]),
    (DecideEntry("2026-12-17", "milestone status", "codeteam-jj", "lanes", "M1 done"),
     [(MIXED, 0), (MIXED_MILESTONE_FILED, 0), (MIXED_MILESTONE_NEW, 0), (OK, 0), (OK, 0)], True,
     [SEARCH,
      ("moot_file_fact", {"subject": "lanes", "predicate": "milestone status codeteam-jj", "object": "M1 done"}),
      SEARCH,
      ("moot_retire_fact", {"fact_id": "2", "reason": "superseded"})]),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(MIXED, 0), (FILED, 0), (MIXED_DECISION_NEW, 0), (OK, 0), (OK, 0)], True,
     [SEARCH, FILE, SEARCH, RETIRE]),
    (DecideEntry("2026-12-17", "decided", "codeteam-jj", "lanes", "cut"),
     [(BOTH, 0), (OK, 0), (OK, 0), (OK, 0)], True,
     [SEARCH, RETIRE]),
], ids=["retires-older", "new-subject", "milestone", "failure", "retire-no-answer", "full-page",
        "slow-filing-landed", "filing-fails-keeps-old", "readback-timeout", "readback-missing",
        "milestone-keeps-decision", "decision-keeps-others", "rerun-identical"])
def test_moot_file(entry, response, expected, calls, moot_script):
    net, call = moot_script(response)
    result = MootDecideStore(net, "codeteam-jj", call).file(entry)
    if expected is True:
        assert result is True
    else:
        assert getattr(result, "text", None) == expected
    assert len(net.requests) == len(calls)
    for (method, url, body, headers, timeout), call in zip(net.requests, calls):
        assert (method, url) == ("POST", "http://127.0.0.1:4242")
        assert json.loads(body)["params"] == {"name": call[0], "arguments": call[1]}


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
    (b'{"result":{"isError":true}}', None),
    (None, None),
    (FULL_PAGE, None),
], ids=["facts", "tool-error", "no-route", "full-page"])
def test_moot_entries(response, expected, moot_script):
    net, call = moot_script(response)
    assert MootDecideStore(net, "codeteam-jj", call).entries("lanes") == expected
    assert len(net.requests) == 1
    method, url, body, headers, timeout = net.requests[0]
    assert (method, url) == ("POST", "http://127.0.0.1:4242")
    assert json.loads(body) == {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                "params": {"name": "moot_fact_search", "arguments": {"subject": "lanes", "limit": 100}}}
