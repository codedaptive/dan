import pytest

from zone_tool.print_done import print_done


@pytest.mark.parametrize(
    ("job", "expected"),
    [pytest.param(
        {"ticket": "j", "submitted": 100.0, "started": 400.4, "finished": 402.0, "exit": 0, "record": None},
        "zone-tool: queued 300 s, ran 2 s (job j)\nzone-test: PASS (exit 0); record None\n",
        id="no-record-path",
    )],
)
def test_print_done(tmp_path, capsys, job, expected):
    try:
        print_done(tmp_path, job)
    except TypeError as exc:
        assert False, f"print_done raised {exc!r}"
    assert capsys.readouterr().out == expected
