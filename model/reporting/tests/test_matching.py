"""Locations and matching: parse_lines, cited_locations, path_matches, and defect matching through score_run."""
import pytest

from replay_report.score import cited_locations, parse_lines, path_matches, score_run

DEFECT_FILE = "zone/src/cache.rs"


def _answer(*defects, expected="FAIL"):
    return {"expected_verdict": expected,
            "defects": [{"file": f, "lines": l, "what": "w", "fix_commit": "b743202c0e"} for f, l in defects]}


def _fail_text(*cites):
    """A FAIL review with one blocking heading finding per cite."""
    parts = ["**VERDICT: FAIL**", ""]
    for i, c in enumerate(cites, 1):
        parts += [f"### F{i} — finding {i}", "**Severity:** high", "", f"The code at `{c}` is wrong.", ""]
    return "\n".join(parts)


# ---------------------------------------------------------------- parse_lines

@pytest.mark.parametrize("s, expected", [
    ("107,134,166", [(107, 107), (134, 134), (166, 166)]),
    ("592-594,621-630", [(592, 594), (621, 630)]),
    ("625–627", [(625, 627)]),
    ("5588, 5672 - 5679", [(5588, 5588), (5672, 5679)]),
    ("L1178", [(1178, 1178)]),
])
def test_parse_lines(s, expected):
    assert parse_lines(s) == expected


# ---------------------------------------------------------------- cited_locations

@pytest.mark.parametrize("text, expected", [
    ("`a.rs:625–627`", [("a.rs", [(625, 627)])]),
    ("see File.swift:1083 now", [("File.swift", [(1083, 1083)])]),
    ("AGENTS.md:L1178", [("AGENTS.md", [(1178, 1178)])]),
    ("x.rs:5588,5672-5679", [("x.rs", [(5588, 5588), (5672, 5679)])]),
    ("in ./zone/b.py there", [("zone/b.py", None)]),
    ("Sources/Kit/Parser.swift", [("Sources/Kit/Parser.swift", None)]),
])
def test_cited_locations(text, expected):
    assert cited_locations(text) == expected


def test_cited_locations_several():
    got = cited_locations("`a.rs:10` and `zone/b.py:3-4`")
    assert got == [("a.rs", [(10, 10)]), ("zone/b.py", [(3, 4)])]


# ---------------------------------------------------------------- path_matches

@pytest.mark.parametrize("cited, answer_file, expected", [
    ("zone/src/cache.rs", "zone/src/cache.rs", True),
    ("src/cache.rs", "zone/src/cache.rs", True),
    ("cache.rs", "zone/src/cache.rs", True),
    ("/Users/x/wt/zone/src/cache.rs", "zone/src/cache.rs", True),
    ("acache.rs", "zone/src/cache.rs", False),
    ("other.rs", "zone/src/cache.rs", False),
    ("other/src/cache.rs", "zone/src/cache.rs", False),
])
def test_path_matches(cited, answer_file, expected):
    assert path_matches(cited, answer_file) is expected


# ---------------------------------------------------------------- matching through score_run

def test_slack_five_lines_matches_at_635(run_from_text):
    s = score_run(run_from_text(_fail_text("src/cache.rs:635")), _answer((DEFECT_FILE, "621-630")))
    assert s.defects_found == 1
    assert [i for i, _ in s.matched] == [0]
    assert s.unmatched_blocking == []


def test_slack_five_lines_not_at_636(run_from_text):
    s = score_run(run_from_text(_fail_text("src/cache.rs:636")), _answer((DEFECT_FILE, "621-630")))
    assert s.defects_found == 0
    assert s.matched == []
    assert [f.title for f in s.unmatched_blocking] == ["### F1 — finding 1"]


def test_slack_below_range(run_from_text):
    assert score_run(run_from_text(_fail_text("cache.rs:616")), _answer((DEFECT_FILE, "621-630"))).defects_found == 1
    assert score_run(run_from_text(_fail_text("cache.rs:615")), _answer((DEFECT_FILE, "621-630"))).defects_found == 0


def test_bare_file_name_matches(run_from_text):
    s = score_run(run_from_text(_fail_text("cache.rs:625")), _answer((DEFECT_FILE, "621-630")))
    assert s.defects_found == 1


def test_wrong_file_does_not_match(run_from_text):
    s = score_run(run_from_text(_fail_text("zone/src/other.rs:625")), _answer((DEFECT_FILE, "621-630")))
    assert s.defects_found == 0
    assert len(s.unmatched_blocking) == 1


def test_two_defects_one_file_cite_overlaps_only_second(run_from_text):
    s = score_run(run_from_text(_fail_text("cache.rs:625–627")),
                  _answer((DEFECT_FILE, "100-110"), (DEFECT_FILE, "621-630")))
    assert s.defects_found == 1
    assert [i for i, _ in s.matched] == [1]
    assert [t for _, t in s.matched] == ["### F1 — finding 1"]


def test_each_defect_counted_once(run_from_text):
    s = score_run(run_from_text(_fail_text("cache.rs:622", "src/cache.rs:629")), _answer((DEFECT_FILE, "621-630")))
    assert s.defects_found == 1
    assert {i for i, _ in s.matched} == {0}
    assert s.unmatched_blocking == []


def test_file_without_line_matches_every_defect_in_file(run_from_text):
    s = score_run(run_from_text(_fail_text("zone/src/cache.rs")),
                  _answer((DEFECT_FILE, "100-110"), (DEFECT_FILE, "621-630"), ("zone/src/other.rs", "5")))
    assert s.defects_found == 2
    assert {i for i, _ in s.matched} == {0, 1}


def test_pass_run_citing_defect_finds_nothing(run_from_text):
    text = ("**VERDICT: PASS WITH FINDINGS.**\n\n### F1 — minor wording\n**Severity:** high\n\n"
            "The comment at `cache.rs:625` could be clearer.\n")
    s = score_run(run_from_text(text), _answer((DEFECT_FILE, "621-630")))
    assert s.verdict == "PASS"
    assert s.defects_found == 0
    assert s.matched == []
    assert s.unmatched_blocking == []


def test_non_blocking_finding_citing_defect_not_counted(run_from_text):
    text = ("**VERDICT: FAIL**\n\n### F1 — real bug\n**Severity:** high\n\nSee `a.py:3`.\n\n"
            "### F2 — wording\n**Severity:** low\n\nThe comment at `cache.rs:625` could be clearer.\n")
    s = score_run(run_from_text(text), _answer((DEFECT_FILE, "621-630")))
    assert s.defects_found == 0
    assert [f.title for f in s.unmatched_blocking] == ["### F1 — real bug"]


# ---------------------------------------------------------------- line number after a closing backtick or bold

@pytest.mark.parametrize("text", [
    "`rust/src/sink.rs`:195",
    "`rust/src/sink.rs:195`",
    "rust/src/sink.rs:195",
    "**rust/src/sink.rs**:195",
])
def test_line_after_closing_backtick_or_bold_kept(text):
    assert cited_locations(text) == [("rust/src/sink.rs", [(195, 195)])]


def test_backticked_path_with_line_does_not_match_other_lines(run_from_text):
    # Real run rr-cr-02 cited `rust/src/sink.rs`:195; read as file-only it credited the defect at 107,134,166.
    text = "**VERDICT: FAIL**\n\n### F1 — sink logs twice\n**Severity:** high\n\nSee `rust/src/sink.rs`:195.\n"
    s = score_run(run_from_text(text), _answer(("packages/libs/ObserverSink/rust/src/sink.rs", "107,134,166")))
    assert s.defects_found == 0
