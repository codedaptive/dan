"""ZIT: real CLI, record_plan and lookup together write a real plan record file."""

import json

import pytest


@pytest.mark.parametrize(
    "checkpoint,blocked,expected_exit,expect_note,usable",
    [
        pytest.param((3, '{"fresh": false, "pending": 0}'), False, 0, True, False, id="unusable-recorded"),
        pytest.param((3, '{"fresh": false, "pending": 0}'), True, 3, False, False, id="unusable-write-fails"),
        pytest.param((0, '{"fresh": true, "pending": 0}'), False, 0, False, True, id="usable-recorded"),
    ],
)
def test_preflight_lookup_cli_record(runtime_codeteam, fake_codegraph, preflight_cli_tree, capsys,
                                     checkpoint, blocked, expected_exit, expect_note, usable):
    tree, record = preflight_cli_tree
    if blocked:
        record.mkdir()
    fake_codegraph[("codegraph", "checkpoint")] = checkpoint
    files = ["alpha.py"]

    result = runtime_codeteam.preflight_lookup_cli(str(tree), files)
    output = capsys.readouterr().out.splitlines()

    assert result == expected_exit
    notes = [line for line in output if line.startswith("NOTE codegraph:")]
    if expect_note:
        assert notes == [f"NOTE codegraph: {tree.resolve()} gave no codegraph result; plan recorded; check the radius with the rg fallback above"]
        assert output[-1] == notes[0]
    else:
        assert notes == []
    if blocked:
        assert record.is_dir()
        assert list(record.iterdir()) == []
    else:
        lines = record.read_text().splitlines()
        assert len(lines) == 1
        entry = json.loads(lines[0])
        assert entry["files"] == files
        assert entry["time"]
    if usable:
        assert output == [
            f"preflight-lookup: {tree.resolve()}",
            "== alpha.py",
            "  symbol alpha function :4",
            "    caller beta caller.py:8",
            "    impact gamma impact.py:12",
            "== tests",
            "  test tests/test_alpha.py",
        ]
