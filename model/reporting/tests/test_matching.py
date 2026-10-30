"""Locations and candidates: parse_lines, cited_locations, path_matches, and the file + line candidates score_run
proposes (never counted as defects found)."""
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


# ---------------------------------------------------------------- candidates through score_run
# Candidates are proposals only: without a scorer reading, defects_found stays None whatever they propose.

def test_slack_five_lines_proposes_at_635(run_from_text):
    s = score_run(run_from_text(_fail_text("src/cache.rs:635")), _answer((DEFECT_FILE, "621-630")))
    assert [n for n, _ in s.candidates] == [1]
    assert s.unmatched_blocking == []
    assert s.defects_found is None


def test_slack_five_lines_not_at_636(run_from_text):
    s = score_run(run_from_text(_fail_text("src/cache.rs:636")), _answer((DEFECT_FILE, "621-630")))
    assert s.candidates == []
    assert [f.title for f in s.unmatched_blocking] == ["### F1 — finding 1"]


def test_slack_below_range(run_from_text):
    assert len(score_run(run_from_text(_fail_text("cache.rs:616")), _answer((DEFECT_FILE, "621-630"))).candidates) == 1
    assert len(score_run(run_from_text(_fail_text("cache.rs:615")), _answer((DEFECT_FILE, "621-630"))).candidates) == 0


def test_bare_file_name_proposes(run_from_text):
    s = score_run(run_from_text(_fail_text("cache.rs:625")), _answer((DEFECT_FILE, "621-630")))
    assert len(s.candidates) == 1


def test_wrong_file_proposes_nothing(run_from_text):
    s = score_run(run_from_text(_fail_text("zone/src/other.rs:625")), _answer((DEFECT_FILE, "621-630")))
    assert s.candidates == []
    assert len(s.unmatched_blocking) == 1


def test_two_defects_one_file_cite_overlaps_only_second(run_from_text):
    s = score_run(run_from_text(_fail_text("cache.rs:625–627")),
                  _answer((DEFECT_FILE, "100-110"), (DEFECT_FILE, "621-630")))
    # Defect numbers are 1-based, like the scorer's n.
    assert s.candidates == [(2, "### F1 — finding 1")]


def test_each_defect_listed_once(run_from_text):
    s = score_run(run_from_text(_fail_text("cache.rs:622", "src/cache.rs:629")), _answer((DEFECT_FILE, "621-630")))
    assert [n for n, _ in s.candidates] == [1]
    assert s.unmatched_blocking == []


def test_file_without_line_proposed_for_every_defect_in_file(run_from_text):
    s = score_run(run_from_text(_fail_text("zone/src/cache.rs")),
                  _answer((DEFECT_FILE, "100-110"), (DEFECT_FILE, "621-630"), ("zone/src/other.rs", "5")))
    assert {n for n, _ in s.candidates} == {1, 2}


def test_pass_run_citing_defect_proposes_nothing(run_from_text):
    text = ("**VERDICT: PASS WITH FINDINGS.**\n\n### F1 — minor wording\n**Severity:** high\n\n"
            "The comment at `cache.rs:625` could be clearer.\n")
    s = score_run(run_from_text(text), _answer((DEFECT_FILE, "621-630")))
    assert s.verdict == "PASS"
    assert s.candidates == []
    assert s.unmatched_blocking == []


def test_non_blocking_finding_citing_defect_not_proposed(run_from_text):
    text = ("**VERDICT: FAIL**\n\n### F1 — real bug\n**Severity:** high\n\nSee `a.py:3`.\n\n"
            "### F2 — wording\n**Severity:** low\n\nThe comment at `cache.rs:625` could be clearer.\n")
    s = score_run(run_from_text(text), _answer((DEFECT_FILE, "621-630")))
    assert s.candidates == []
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
    # A backticked path closed before the colon (`rust/src/sink.rs`:195, from run rr-cr-02) keeps its line, so it is
    # not proposed for the defect at 107,134,166 in the same file.
    text = "**VERDICT: FAIL**\n\n### F1 — sink logs twice\n**Severity:** high\n\nSee `rust/src/sink.rs`:195.\n"
    s = score_run(run_from_text(text), _answer(("packages/libs/ObserverSink/rust/src/sink.rs", "107,134,166")))
    assert s.candidates == []
