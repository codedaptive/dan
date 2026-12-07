from importlib import import_module

import pytest

from codeteam2.deck.read_savings import read_savings

# A good line after each bad one: a bad line is skipped without losing the next.
GOOD = b'{"session":"Coord-a","time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":2,"baseline_tokens":10}\n'
GOOD_RECORD = {"tool": "ts", "time": 1.0, "folder": "/a", "saving": 8}
GOOD_2026 = b'{"session":"Coord-a","time":"2026-11-20T12:00:00Z","folder":"/good","output_tokens":2,"baseline_tokens":10}\n'
GOOD_2026_RECORD = {"tool": "ts", "time": 1795176000.0, "folder": "/good", "saving": 8}


def put(root, tool, content):
    path = root / tool / "savings.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def at(time, folder, output_tokens, baseline_tokens=10):
    return ('{"session":"Coord-a","time":"' + time + '","folder":"' + folder + '","output_tokens":' + str(output_tokens)
            + ',"baseline_tokens":' + str(baseline_tokens) + '}\n').encode()


BAD_LINES = [
    b'not json', b'[]', b'null',
    b'{"session":"Coord-a","time":"1970-01-01T00:00:01Z","folder":"/a","baseline_tokens":10}',
    b'{"session":"Coord-a","time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":2}',
    b'{"session":"Coord-a","time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":true,"baseline_tokens":10}',
    b'{"session":"Coord-a","time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":2,"baseline_tokens":false}',
    b'{"session":"Coord-a","time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":"2","baseline_tokens":10}',
    b'{"session":"Coord-a","time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":2,"baseline_tokens":"10"}',
    b'{"session":"Coord-a","time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":NaN,"baseline_tokens":10}',
    b'{"session":"Coord-a","time":"1970-01-01T00:00:01Z","folder":"/a","output_tokens":2,"baseline_tokens":Infinity}',
    b'{"session":"Coord-a","time":"1970-01-01T00:00:01","folder":"/a","output_tokens":2,"baseline_tokens":10}',
    b'{"session":"Coord-a","time":"bad","folder":"/a","output_tokens":2,"baseline_tokens":10}',
    b'{"session":"Coord-a","time":42,"folder":"/a","output_tokens":2,"baseline_tokens":10}',
    b'{"session":"Coord-a","time":"1970-01-01T00:00:01Z","output_tokens":2,"baseline_tokens":10}',
    b'{"session":"Coord-a","time":"1970-01-01T00:00:01Z","folder":"","output_tokens":2,"baseline_tokens":10}',
    b'{"session":"Coord-a","time":"1970-01-01T00:00:01Z","folder":3,"output_tokens":2,"baseline_tokens":10}',
    b'\xff',
]
# Times that are not RFC 3339 UTC in the extended form, or not a real calendar time, or not ASCII digits.
BAD_TIMES = {
    "minus_zero": "2026-11-20T12:00:00-00:00", "basic_offset": "2026-11-20T12:00:00+0000",
    "basic_form": "20261120T120000Z", "plus_one": "2026-11-20T12:00:00+01:00", "second_60": "2026-11-20T12:00:60Z",
    "second_61": "2026-11-20T23:59:61Z",
    "non_ascii_year": "٢٠٢٦-11-20T12:00:00Z", "non_ascii_month": "2026-١١-20T12:00:00Z",
    "non_ascii_day": "2026-11-٢٠T12:00:00Z", "non_ascii_hour": "2026-11-20T١٢:00:00Z",
    "non_ascii_minute": "2026-11-20T12:٠٠:00Z", "non_ascii_second": "2026-11-20T12:00:٠٠Z",
    "non_ascii_fraction": "2026-11-20T12:00:00.٥Z", "month_out_of_range": "2026-13-20T12:00:00Z",
}
# RFC 3339 UTC spellings that are accepted, with the epoch each gives.
GOOD_TIMES = {
    "lowercase_t": ("2026-11-20t12:00:00Z", 1795176000.0),
    "space_separator": ("2026-11-20 12:00:00Z", 1795176000.0),
    "lowercase_z": ("2026-11-20T12:00:00z", 1795176000.0),
    "lowercase_t_and_z": ("2026-11-20t12:00:00z", 1795176000.0),
    "space_plus_zero": ("2026-11-20 12:00:00+00:00", 1795176000.0),
    "fraction": ("2026-11-20T12:00:00.25Z", 1795176000.25),
    "leap_second": ("2026-11-20T23:59:60Z", 1795219199.0),
    "fractional_leap_second": ("2026-11-20T23:59:60.5Z", 1795219199.5),
    # Truncated to microseconds, so it stays on 2026-11-20.
    "fraction_beyond_microseconds_at_day_end": ("2026-11-20T23:59:59.9999999Z", 1795219199.999999),
}

ROWS = [
    *(pytest.param({"tessera": b'{"time":"1970-01-01T00:00:02Z","folder":"/a","output_tokens":1,"baseline_tokens":20' + session + b'}\n' + GOOD},
                   [{"tool": "ts", "time": 1.0, "folder": "/a", "saving": 8}], id=name)
      for name, session in [("session_missing", b''), ("session_empty", b',"session":""'),
                            ("session_number", b',"session":3'), ("session_null", b',"session":null')]),
    pytest.param({"tessera": b'{"time":"1970-01-01T00:00:02Z","folder":"/a","output_tokens":1,"baseline_tokens":20,"session":"  "}\n' + GOOD},
                 [{"tool": "ts", "time": 2.0, "folder": "/a", "saving": 19},
                  {"tool": "ts", "time": 1.0, "folder": "/a", "saving": 8}], id="session_whitespace"),
    pytest.param({"tessera": b'{"time":"1970-01-01T00:00:02Z","folder":"/a","verb":"query","output_tokens":2,"baseline_tokens":10,"session":"Coord-a"}\n'
                  b'{"time":"1970-01-01T00:00:03Z","folder":"/a","verb":"query","output_tokens":1,"baseline_tokens":100}\n'
                  b'{"time":"1970-01-01T00:00:04Z","folder":"/a","verb":"search","output_tokens":3,"baseline_tokens":10,"session":"Coord-b"}\n' + GOOD},
                 [{"tool": "ts", "time": 2.0, "folder": "/a", "saving": 8},
                  {"tool": "ts", "time": 4.0, "folder": "/a", "saving": 7},
                  {"tool": "ts", "time": 1.0, "folder": "/a", "saving": 8}], id="real_line_shapes"),
    pytest.param({"ccwuji": at("1970-01-01T00:00:03Z", "/m", 8, 2),
                  "cctao": at("1970-01-01T00:00:02+00:00", "/t", 1, 4),
                  "tessera": GOOD + at("1970-01-01T00:00:04Z", "/b", 3, 4)},
                 [{"tool": "ts", "time": 1.0, "folder": "/a", "saving": 8},
                  {"tool": "ts", "time": 4.0, "folder": "/b", "saving": 1},
                  {"tool": "cctao", "time": 2.0, "folder": "/t", "saving": 3},
                  {"tool": "ccwuji", "time": 3.0, "folder": "/m", "saving": -6}], id="order_and_negative_saving"),
    *(pytest.param({"tessera": bad + b"\n" + GOOD}, [GOOD_RECORD], id=f"bad_line_{i}")
      for i, bad in enumerate(BAD_LINES)),
    *(pytest.param({"tessera": at(time, "/bad", 1) + GOOD_2026}, [GOOD_2026_RECORD], id=f"bad_time_{name}")
      for name, time in BAD_TIMES.items()),
    *(pytest.param({"tessera": at(time, "/accepted", 1) + GOOD_2026},
                   [{"tool": "ts", "time": epoch, "folder": "/accepted", "saving": 9}, GOOD_2026_RECORD],
                   id=f"good_time_{name}")
      for name, (time, epoch) in GOOD_TIMES.items()),
    pytest.param({"tessera": at("1970-01-01T00:00:01Z", "~/x", 1) + at("1970-01-01T00:00:02Z", "rel/x", 1)
                  + at("1970-01-01T00:00:03Z", "/x", 1)},
                 [{"tool": "ts", "time": 3.0, "folder": "/x", "saving": 9}], id="folder_must_be_absolute"),
    pytest.param({"tessera": at("1970-01-01T00:00:01Z", "/x", "1500.0", 2000) + at("1970-01-01T00:00:02Z", "/x", 1, 12.5)
                  + at("1970-01-01T00:00:03Z", "/x", 12.5, 20) + at("1970-01-01T00:00:04Z", "/x", 1, "1500.0")
                  + at("1970-01-01T00:00:05Z", "/x", 1)},
                 [{"tool": "ts", "time": 5.0, "folder": "/x", "saving": 9}], id="float_tokens_even_integral"),
    pytest.param({"tessera": at("1970-01-01T01:00:01+01:00", "/x", 1) + at("1970-01-01T00:00:02Z", "/x", 1)
                  + at("1970-01-01T00:00:03+00:00", "/x", 2)},
                 [{"tool": "ts", "time": 2.0, "folder": "/x", "saving": 9},
                  {"tool": "ts", "time": 3.0, "folder": "/x", "saving": 8}], id="zero_offset_z_and_plus_zero"),
    pytest.param({"tessera": b'{"session":"Coord-a","time":"2026-11-20T12:00:00.5Z","folder":"/a","output_tokens":2,"baseline_tokens":10}\n'},
                 [{"tool": "ts", "time": 1795176000.5, "folder": "/a", "saving": 8}], id="fractional_seconds_with_z"),
    pytest.param({"temperare": at("1970-01-01T00:00:01Z", "/a", 2)}, [], id="old_temperare_folder_is_not_read"),
    pytest.param({"mortar": GOOD}, [], id="old_mortar_folder_is_not_read"),
    pytest.param({"tessera": b""}, [], id="empty_file"),
    pytest.param({"tessera": None, "ccwuji": GOOD}, [{"tool": "ccwuji", "time": 1.0, "folder": "/a", "saving": 8}],
                 id="unreadable_tool_file_does_not_hide_others"),
]


@pytest.mark.parametrize(("files", "want"), ROWS)
def test_read_savings(tmp_path, files, want):
    """files: tool folder -> savings.jsonl bytes; None puts a folder where the file should be."""
    before = {}
    for tool, content in files.items():
        if content is None:
            (tmp_path / tool / "savings.jsonl").mkdir(parents=True)
        else:
            path = put(tmp_path, tool, content)
            before[path] = (path.read_bytes(), path.stat().st_mtime_ns)
    assert read_savings(tmp_path) == want
    for path, state in before.items():
        assert (path.read_bytes(), path.stat().st_mtime_ns) == state


@pytest.mark.parametrize(("xdg_value", "ccwuji_record"), [
    pytest.param("absolute", {"tool": "ccwuji", "time": 4.0, "folder": "/xdg", "saving": 6}, id="xdg_set_absolute"),
    pytest.param(None, {"tool": "ccwuji", "time": 3.0, "folder": "/home", "saving": 7}, id="xdg_unset"),
    pytest.param("", {"tool": "ccwuji", "time": 3.0, "folder": "/home", "saving": 7}, id="xdg_empty"),
    pytest.param("relative", {"tool": "ccwuji", "time": 3.0, "folder": "/home", "saving": 7}, id="xdg_relative"),
])
def test_read_savings_default_root(tmp_path, monkeypatch, xdg_value, ccwuji_record):
    home_state = tmp_path / "home" / ".local" / "state"
    xdg = tmp_path / "xdg"
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    if xdg_value is None:
        monkeypatch.delenv("XDG_STATE_HOME", raising=False)
    else:
        monkeypatch.setenv("XDG_STATE_HOME", str(xdg) if xdg_value == "absolute" else xdg_value)
    put(home_state, "tessera", at("1970-01-01T00:00:01Z", "/home", 2))
    put(home_state, "cctao", at("1970-01-01T00:00:02Z", "/home", 3))
    put(home_state, "ccwuji", at("1970-01-01T00:00:03Z", "/home", 3))
    put(xdg, "tessera", at("1970-01-01T00:00:04Z", "/xdg", 1))
    put(xdg, "cctao", at("1970-01-01T00:00:04Z", "/xdg", 1))
    put(xdg, "ccwuji", at("1970-01-01T00:00:04Z", "/xdg", 4))
    assert read_savings() == [
        {"tool": "ts", "time": 1.0, "folder": "/home", "saving": 8},
        {"tool": "cctao", "time": 2.0, "folder": "/home", "saving": 7},
        ccwuji_record,
    ]


def test_json_recursion_error_skips_only_the_bad_line(tmp_path, monkeypatch):
    put(tmp_path, "tessera", b'{"deep":true}\n' + GOOD)
    module = import_module("codeteam2.deck.read_savings")
    original = module.json.loads

    def loads(line, *args, **kwargs):
        if line.strip() == '{"deep":true}':
            raise RecursionError("nested JSON")
        return original(line, *args, **kwargs)

    monkeypatch.setattr(module.json, "loads", loads)
    assert read_savings(tmp_path) == [GOOD_RECORD]
