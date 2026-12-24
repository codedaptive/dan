# codechi:test zut
import json
from io import StringIO
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.runtime.doors.cmd_decide import cmd_decide
from dan.runtime.doors.cmd_milestone import cmd_milestone


OK = b'{"result":{"structuredContent":{"data":{}}}}'
FILED = b'{"result":{"structuredContent":{"data":{"fact_id":"99999999-9999-4999-8999-999999999999","subject":"lanes","predicate":"decided","object":"cut"}}}}'


@pytest.mark.parametrize("command, subject, predicate", [
    (cmd_decide, "lanes", "decided"),
    (cmd_milestone, "codeteam-jj", "milestone status codeteam-jj"),
], ids=["decide", "milestone"])
@pytest.mark.parametrize("outcome", ["confirmed", "missing", "unknown", "failure-text", "retire-failed"])
def test_commands_file_outcome(command, subject, predicate, outcome, moot_script):
    old = {"fact_id": "1", "subject": subject, "predicate": predicate, "object": "old", "state": "active"}
    new = {"fact_id": "99999999-9999-4999-8999-999999999999", "subject": subject,
           "predicate": predicate, "object": "cut", "state": "active"}
    active = json.dumps({"result": {"structuredContent": {"data": {"facts": [old]}}}}).encode()
    both = json.dumps({"result": {"structuredContent": {"data": {"facts": [old, new]}}}}).encode()
    filed = FILED.replace(b'lanes', subject.encode()).replace(b'decided', predicate.encode())
    answers = [(active, 0)] + {
        "confirmed": [(filed, 0), (both, 0), (OK, 0)],
        "missing": [(OK, 61), (active, 0)],
        "unknown": [(filed, 0), (None, 0)],
        "failure-text": [(active, 0)],
        "retire-failed": [(filed, 0), (both, 0), (OK, 61)],
    }[outcome]
    home = Path("/memory")
    clock = FakeClock()
    files = FakeFiles(home / ".claude" / "plugins", clock=clock)
    files.write_text(home / ".claude" / "plugins" / "installed_plugins.json", '{"plugins":{"mootx01@x":{}}}')
    output = StringIO()
    net, call = moot_script(answers, clock)
    def call_with_failure(net, tool, arguments):
        if tool == "moot_file_fact":
            return SimpleNamespace(text="fact store is read-only")
        return call(net, tool, arguments)

    session = SimpleNamespace(ports=SimpleNamespace(files=files, clock=clock, stdout=lambda: output),
                              expand=lambda value: str(home), net=net,
                              moot_call=call_with_failure if outcome == "failure-text" else call)
    team = SimpleNamespace(product="codeteam-jj", home=Path("/team"))
    args = SimpleNamespace(subject=subject, list=False, text=["cut"])
    if outcome == "confirmed":
        try:
            command(session, team, args)
        except SystemExit as exc:
            pytest.fail(f"confirmed write exited: {exc}")
        assert output.getvalue() == f"{'decided' if command is cmd_decide else 'milestone status'}: {subject}\n"
    else:
        with pytest.raises(SystemExit) as exc:
            command(session, team, args)
        expected = {
            (cmd_decide, "missing"): "codeteam decide: moot did not confirm the decision was filed: file: no answer",
            (cmd_decide, "unknown"): "codeteam decide: moot did not confirm the decision was filed: read-back: no answer",
            (cmd_decide, "failure-text"): "codeteam decide: moot did not confirm the decision was filed: file: fact store is read-only",
            (cmd_milestone, "missing"): "codeteam milestone: moot did not confirm the milestone status was filed: file: no answer",
            (cmd_milestone, "unknown"): "codeteam milestone: moot did not confirm the milestone status was filed: read-back: no answer",
            (cmd_milestone, "failure-text"): "codeteam milestone: moot did not confirm the milestone status was filed: file: fact store is read-only",
            (cmd_decide, "retire-failed"): "codeteam decide: filed, but older entries were not retired: retire: no answer",
            (cmd_milestone, "retire-failed"): "codeteam milestone: filed, but older entries were not retired: retire: no answer",
        }
        assert str(exc.value) == expected[command, outcome]
        assert output.getvalue() == ""
    tools = [json.loads(request[2])["params"]["name"] for request in net.requests]
    if outcome == "failure-text":
        assert tools == ["moot_fact_search", "moot_fact_search"]
    else:
        assert tools == (["moot_fact_search", "moot_file_fact", "moot_fact_search", "moot_retire_fact"]
                         if outcome in ("confirmed", "retire-failed") else ["moot_fact_search", "moot_file_fact", "moot_fact_search"])
