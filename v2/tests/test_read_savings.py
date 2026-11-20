import sys
from datetime import date, datetime, timezone
from importlib import import_module
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.deck.read_savings import TOOLS, read_savings
from conftest import integration_module  # noqa: E402


def put(root, tool, content):
    path = root / tool / "savings.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def test_tools_use_product_folders_in_label_order():
    assert TOOLS == (("ts", "tessera"), ("tm", "temperare"), ("mr", "mortar"))


@integration_module
def test_records_follow_tool_and_file_order_and_keep_negative_savings(tmp_path):
    put(tmp_path, "mortar", b'{"time":"1970-01-01T00:00:03Z","folder":"/m","output_tokens":8,"baseline_tokens":2}\n')
    put(tmp_path, "temperare", b'{"time":"1970-01-01T00:00:02+00:00","folder":"/t","output_tokens":1,"baseline_tokens":4}\n')
    path = put(tmp_path, "tessera", b'{"time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":2,"baseline_tokens":10}\n{"time":"1970-01-01T00:00:04Z","folder":"/b","output_tokens":3,"baseline_tokens":4}\n')
    before = path.read_bytes(), path.stat().st_mtime_ns
    assert read_savings(tmp_path) == [
        {"tool": "ts", "time": 1.0, "folder": "/a", "saving": 8},
        {"tool": "ts", "time": 4.0, "folder": "/b", "saving": 1},
        {"tool": "tm", "time": 2.0, "folder": "/t", "saving": 3},
        {"tool": "mr", "time": 3.0, "folder": "/m", "saving": -6},
    ]
    assert (path.read_bytes(), path.stat().st_mtime_ns) == before


@integration_module
@pytest.mark.parametrize("bad", [
    b'not json', b'[]', b'null',
    b'{"time":"1970-01-01T00:00:01Z","folder":"/a","baseline_tokens":10}',
    b'{"time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":2}',
    b'{"time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":true,"baseline_tokens":10}',
    b'{"time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":2,"baseline_tokens":false}',
    b'{"time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":"2","baseline_tokens":10}',
    b'{"time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":2,"baseline_tokens":"10"}',
    b'{"time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":NaN,"baseline_tokens":10}',
    b'{"time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":2,"baseline_tokens":Infinity}',
    b'{"time":"1970-01-01T00:00:01","folder":"/a","output_tokens":2,"baseline_tokens":10}',
    b'{"time":"bad","folder":"/a","output_tokens":2,"baseline_tokens":10}',
    b'{"time":42,"folder":"/a","output_tokens":2,"baseline_tokens":10}',
    b'{"time":"1970-01-01T00:00:01Z","output_tokens":2,"baseline_tokens":10}',
    b'{"time":"1970-01-01T00:00:01Z","folder":"","output_tokens":2,"baseline_tokens":10}',
    b'{"time":"1970-01-01T00:00:01Z","folder":3,"output_tokens":2,"baseline_tokens":10}',
    b'\xff',
])
def test_bad_line_is_skipped_without_losing_next_line(tmp_path, bad):
    put(tmp_path, "tessera", bad + b'\n{"time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":2,"baseline_tokens":10}\n')
    assert read_savings(tmp_path) == [{"tool": "ts", "time": 1.0, "folder": "/a", "saving": 8}]


@integration_module
def test_json_recursion_error_skips_only_the_bad_line(tmp_path, monkeypatch):
    put(tmp_path, "tessera", b'{"deep":true}\n'
        b'{"time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":2,"baseline_tokens":10}\n')
    module = import_module("codeteam2.deck.read_savings")
    original = module.json.loads

    def loads(line, *args, **kwargs):
        if line.strip() == '{"deep":true}':
            raise RecursionError("nested JSON")
        return original(line, *args, **kwargs)

    monkeypatch.setattr(module.json, "loads", loads)
    assert read_savings(tmp_path) == [{"tool": "ts", "time": 1.0, "folder": "/a", "saving": 8}]


@integration_module
def test_folder_must_be_an_absolute_path(tmp_path):
    put(tmp_path, "tessera", b'{"time":"1970-01-01T00:00:01Z","folder":"~/x","output_tokens":1,"baseline_tokens":10}\n'
        b'{"time":"1970-01-01T00:00:02Z","folder":"rel/x","output_tokens":1,"baseline_tokens":10}\n'
        b'{"time":"1970-01-01T00:00:03Z","folder":"/x","output_tokens":1,"baseline_tokens":10}\n')
    assert read_savings(tmp_path) == [{"tool": "ts", "time": 3.0, "folder": "/x", "saving": 9}]


@integration_module
def test_float_tokens_are_bad_lines_even_when_integral(tmp_path):
    put(tmp_path, "tessera", b'{"time":"1970-01-01T00:00:01Z","folder":"/x","output_tokens":1500.0,"baseline_tokens":2000}\n'
        b'{"time":"1970-01-01T00:00:02Z","folder":"/x","output_tokens":1,"baseline_tokens":12.5}\n'
        b'{"time":"1970-01-01T00:00:03Z","folder":"/x","output_tokens":12.5,"baseline_tokens":20}\n'
        b'{"time":"1970-01-01T00:00:04Z","folder":"/x","output_tokens":1,"baseline_tokens":1500.0}\n'
        b'{"time":"1970-01-01T00:00:05Z","folder":"/x","output_tokens":1,"baseline_tokens":10}\n')
    assert read_savings(tmp_path) == [{"tool": "ts", "time": 5.0, "folder": "/x", "saving": 9}]


@integration_module
def test_time_requires_zero_offset_and_accepts_z_and_plus_zero(tmp_path):
    put(tmp_path, "tessera", b'{"time":"1970-01-01T01:00:01+01:00","folder":"/x","output_tokens":1,"baseline_tokens":10}\n'
        b'{"time":"1970-01-01T00:00:02Z","folder":"/x","output_tokens":1,"baseline_tokens":10}\n'
        b'{"time":"1970-01-01T00:00:03+00:00","folder":"/x","output_tokens":2,"baseline_tokens":10}\n')
    assert read_savings(tmp_path) == [
        {"tool": "ts", "time": 2.0, "folder": "/x", "saving": 9},
        {"tool": "ts", "time": 3.0, "folder": "/x", "saving": 8},
    ]


@integration_module
@pytest.mark.parametrize("bad_time", [
    "2026-11-20T12:00:00-00:00",
    "2026-11-20T12:00:00+0000",
    "20261120T120000Z",
    "2026-11-20T12:00:00+01:00",
    "2026-11-20T12:00:60Z",
    "2026-11-20T23:59:61Z",
])
def test_non_extended_utc_time_is_skipped_without_losing_next_line(tmp_path, bad_time):
    bad = ('{"time":"' + bad_time + '","folder":"/bad","output_tokens":1,"baseline_tokens":10}\n').encode()
    put(tmp_path, "tessera", bad + b'{"time":"2026-11-20T12:00:00Z","folder":"/good","output_tokens":2,"baseline_tokens":10}\n')
    assert read_savings(tmp_path) == [{"tool": "ts", "time": 1795176000.0, "folder": "/good", "saving": 8}]


@integration_module
@pytest.mark.parametrize(("time", "epoch"), [
    pytest.param("2026-11-20t12:00:00Z", 1795176000.0, id="lowercase_t"),
    pytest.param("2026-11-20 12:00:00Z", 1795176000.0, id="space_separator"),
    pytest.param("2026-11-20T12:00:00z", 1795176000.0, id="lowercase_z"),
    pytest.param("2026-11-20t12:00:00z", 1795176000.0, id="lowercase_t_and_z"),
    pytest.param("2026-11-20 12:00:00+00:00", 1795176000.0, id="space_plus_zero"),
    pytest.param("2026-11-20T12:00:00.25Z", 1795176000.25, id="fraction"),
    pytest.param("2026-11-20T23:59:60Z", 1795219199.0, id="leap_second"),
    pytest.param("2026-11-20T23:59:60.5Z", 1795219199.5, id="fractional_leap_second"),
])
def test_rfc3339_utc_spelling_is_accepted_without_losing_next_line(tmp_path, time, epoch):
    first = ('{"time":"' + time + '","folder":"/accepted","output_tokens":1,"baseline_tokens":10}\n').encode()
    put(tmp_path, "tessera", first + b'{"time":"2026-11-20T12:00:00Z","folder":"/good","output_tokens":2,"baseline_tokens":10}\n')
    assert read_savings(tmp_path) == [
        {"tool": "ts", "time": epoch, "folder": "/accepted", "saving": 9},
        {"tool": "ts", "time": 1795176000.0, "folder": "/good", "saving": 8},
    ]


@integration_module
@pytest.mark.parametrize("bad_time", [
    "٢٠٢٦-11-20T12:00:00Z",
    "2026-١١-20T12:00:00Z",
    "2026-11-٢٠T12:00:00Z",
    "2026-11-20T١٢:00:00Z",
    "2026-11-20T12:٠٠:00Z",
    "2026-11-20T12:00:٠٠Z",
    "2026-11-20T12:00:00.٥Z",
    "2026-13-20T12:00:00Z",
], ids=["non_ascii_year", "non_ascii_month", "non_ascii_day", "non_ascii_hour",
        "non_ascii_minute", "non_ascii_second", "non_ascii_fraction", "month_out_of_range"])
def test_invalid_calendar_or_non_ascii_time_is_skipped_without_losing_next_line(tmp_path, bad_time):
    bad = ('{"time":"' + bad_time + '","folder":"/bad","output_tokens":1,"baseline_tokens":10}\n').encode()
    put(tmp_path, "tessera", bad + b'{"time":"2026-11-20T12:00:00Z","folder":"/good","output_tokens":2,"baseline_tokens":10}\n')
    assert read_savings(tmp_path) == [{"tool": "ts", "time": 1795176000.0, "folder": "/good", "saving": 8}]


@integration_module
def test_fraction_beyond_microseconds_is_truncated_at_day_end(tmp_path):
    put(tmp_path, "tessera", b'{"time":"2026-11-20T23:59:59.9999999Z","folder":"/first","output_tokens":1,"baseline_tokens":10}\n'
        b'{"time":"2026-11-20T12:00:00Z","folder":"/good","output_tokens":2,"baseline_tokens":10}\n')
    records = read_savings(tmp_path)
    assert len(records) == 2
    assert records[1] == {"tool": "ts", "time": 1795176000.0, "folder": "/good", "saving": 8}
    assert records[0] == {"tool": "ts", "time": 1795219199.999999, "folder": "/first", "saving": 9}
    assert datetime.fromtimestamp(records[0]["time"], timezone.utc).date() == date(2026, 11, 20)


@integration_module
def test_fractional_seconds_with_z_are_accepted(tmp_path):
    put(tmp_path, "tessera", b'{"time":"2026-11-20T12:00:00.5Z","folder":"/a","output_tokens":2,"baseline_tokens":10}\n')
    assert read_savings(tmp_path) == [{"tool": "ts", "time": 1795176000.5, "folder": "/a", "saving": 8}]


@integration_module
def test_missing_and_empty_files_give_no_records(tmp_path):
    put(tmp_path, "tessera", b'')
    assert read_savings(tmp_path) == []


@integration_module
def test_unreadable_tool_file_does_not_hide_other_tools(tmp_path):
    (tmp_path / "tessera" / "savings.jsonl").mkdir(parents=True)
    put(tmp_path, "mortar", b'{"time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":2,"baseline_tokens":10}\n')
    assert read_savings(tmp_path) == [{"tool": "mr", "time": 1.0, "folder": "/a", "saving": 8}]
