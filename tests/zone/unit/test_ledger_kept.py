# codechi:test zut
import pytest
from dan.paths.env_name import env_name
from dan.zone.cmd_ledger import cmd_ledger


@pytest.mark.parametrize("args,expected_file,expected_output", [
    pytest.param(
        ["add", "r3"],
        "r1 · queued · wt1\nr2 · review · wt2\nr3 · queued · -\n"
        "kept: /old/one 2026-01-02 a · b · c\n"
        "note: free · text\n"
        "kept: /old/two 2026-02-03  reason  \n"
        "kept: /old/three 2026-03-04 before\x0cafter\n",
        "", id="add",
    ),
    pytest.param(
        ["stage", "r1", "lead", "wt3"],
        "r1 · lead · wt1,wt3\nr2 · review · wt2\n"
        "kept: /old/one 2026-01-02 a · b · c\n"
        "note: free · text\n"
        "kept: /old/two 2026-02-03  reason  \n"
        "kept: /old/three 2026-03-04 before\x0cafter\n",
        "", id="stage",
    ),
    pytest.param(
        ["close", "r1"],
        "r2 · review · wt2\n"
        "kept: /old/one 2026-01-02 a · b · c\n"
        "note: free · text\n"
        "kept: /old/two 2026-02-03  reason  \n"
        "kept: /old/three 2026-03-04 before\x0cafter\n",
        "", id="close",
    ),
    pytest.param(
        ["first", "r2"],
        "r2 · review · wt2\nr1 · queued · wt1\n"
        "kept: /old/one 2026-01-02 a · b · c\n"
        "note: free · text\n"
        "kept: /old/two 2026-02-03  reason  \n"
        "kept: /old/three 2026-03-04 before\x0cafter\n",
        "", id="first",
    ),
    pytest.param(
        [],
        "r1 · queued · wt1\n"
        "kept: /old/one 2026-01-02 a · b · c\n"
        "note: free · text\n"
        "r2 · review · wt2\n"
        "kept: /old/two 2026-02-03  reason  \n"
        "kept: /old/three 2026-03-04 before\x0cafter\n",
        "r1 · queued · wt1\nr2 · review · wt2\n", id="list",
    ),
])
def test_ledger_kept(zone_ports, tmp_path, capsys, args, expected_file, expected_output):
    p = zone_ports
    p.env = {env_name("CODETEAM_LEDGER_ROOT"): str(tmp_path)}
    ledger = tmp_path / ".ledger.md"
    p.files.write_text(
        ledger,
        "r1 · queued · wt1\n"
        "kept: /old/one 2026-01-02 a · b · c\n"
        "note: free · text\n"
        "r2 · review · wt2\n"
        "kept: /old/two 2026-02-03  reason  \n"
        "kept: /old/three 2026-03-04 before\x0cafter\n",
    )
    assert cmd_ledger(args, ports=p) == 0
    assert capsys.readouterr().out == expected_output
    assert p.files.read_text(ledger) == expected_file
