"""Gates for the measure tools: normcost2.call_usd prices, an isolated import of calibrate.py and normcost2.py,
the shape of slices.csv and its REWORK-TO-LEAD row, calibrate.load_slices, and the .gitignore of derived outputs.

call_usd expectations are written by hand from the "Per model" table of
/Users/bob/devlop/team-codeteam/design/Designer-Model/ledger/reports/how-to-call-models-2026-10-29.md
($ per 1M tokens), not read from prices.PRICE, so a wrong price row or a wrong token sum fails here.
"""
import csv
import importlib.util
import os
import subprocess
import sys

import pytest

# Real processes belong in the integration group.
integration = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP") != "integration",
    reason="integration: real process; set CODETEAM_TEST_GROUP=integration",
)

ZONE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKTREE = os.path.dirname(os.path.dirname(ZONE))
CALIBRATE = os.path.join(ZONE, "calibrate.py")
NORMCOST2 = os.path.join(ZONE, "normcost2.py")
SLICES = os.path.join(ZONE, "slices.csv")
NORMCOST2_OUT = os.path.join(ZONE, "normcost2.out")


def _load(name, path):
    # Loaded per test, not at collection, so a missing file fails each test on its own.
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def normcost2():
    return _load("normcost2_under_test", NORMCOST2)


@pytest.fixture(scope="module")
def calibrate():
    return _load("calibrate_under_test", CALIBRATE)


# (model, usage, expected $). Opus 5.5: input 4, 5m write 5, 1h write 8, cache read .20, output 20.
CALL_USD = [
    ("claude-opus-5-5", {"input_tokens": 1_000_000}, 4.0),
    ("claude-opus-5-5", {"output_tokens": 1_000_000}, 20.0),
    ("claude-opus-5-5", {"cache_read_input_tokens": 1_000_000}, 0.20),
    # No cache_creation breakdown: the flat count is billed at the 5m write rate.
    ("claude-opus-5-5", {"cache_creation_input_tokens": 1_000_000}, 5.0),
    ("claude-opus-5-5", {"cache_creation": {"ephemeral_1h_input_tokens": 1_000_000}}, 8.0),
    # The breakdown and the flat count describe the same tokens: counted once.
    ("claude-opus-5-5", {"cache_creation": {"ephemeral_5m_input_tokens": 1_000_000},
                         "cache_creation_input_tokens": 1_000_000}, 5.0),
    # A candidate model outside the Claude families.
    ("deepseek-flash", {"input_tokens": 1_000_000}, 0.30),
    # Sol: prompt above 272k doubles the input rate (2 -> 4 per M).
    ("gpt-6.1-sol", {"input_tokens": 300_000}, 1.2),
    # Haiku: prompt above 100k bills input at .50 per M.
    ("claude-haiku-5-5", {"input_tokens": 200_000}, 0.10),
]


@pytest.mark.parametrize("model,usage,usd", CALL_USD,
                         ids=[f"{m}-{'+'.join(sorted(u))}" for m, u, _ in CALL_USD])
def test_call_usd_vectors(normcost2, model, usage, usd):
    assert normcost2.call_usd(model, usage) == pytest.approx(usd)


def test_call_usd_unpriced_model_is_none(normcost2):
    # None, never 0: an unpriced call must not read as free.
    assert normcost2.call_usd("mystery-model-9", {"input_tokens": 1_000_000}) is None


@integration
def test_isolated_import_from_any_cwd_writes_no_output(tmp_path):
    # Importing calibrate reads slices.csv (load_slices at import); the import must not write normcost2.out.
    # -I drops cwd and PYTHON* env from sys.path; HOME=tmp_path means no transcripts exist to scan.
    before = os.stat(NORMCOST2_OUT).st_mtime_ns if os.path.exists(NORMCOST2_OUT) else None
    code = (
        "import importlib.util\n"
        "def load(n, p):\n"
        "    s = importlib.util.spec_from_file_location(n, p)\n"
        "    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m\n"
        f"c = load('calibrate', {CALIBRATE!r})\n"
        "assert callable(c.final_report) and callable(c.seat_of)\n"
        f"load('normcost2', {NORMCOST2!r})\n"
        "print('ok')\n"
    )
    env = dict(os.environ, HOME=str(tmp_path))
    r = subprocess.run([sys.executable, "-I", "-c", code], cwd=tmp_path, env=env,
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "ok"
    after = os.stat(NORMCOST2_OUT).st_mtime_ns if os.path.exists(NORMCOST2_OUT) else None
    assert after == before


def test_slices_csv_shape_and_rework_row():
    with open(SLICES, newline="") as f:
        rows = list(csv.reader(f))
    assert rows[0] == ["window", "start", "end", "note"]
    # Only the REWORK-TO-LEAD row is held to 4 fields: five rows (CTX1, FOLD, ORC-OPUS, CEIL-medium,
    # CEIL-medium-full) carry unquoted commas in their notes, which calibrate tolerates because it reads only each
    # note's prefix.
    raw = [r for r in rows if r and r[0] == "REWORK-TO-LEAD"]
    assert len(raw) == 1 and len(raw[0]) == 4, raw
    with open(SLICES, newline="") as f:
        rework = [r for r in csv.DictReader(f) if r["window"] == "REWORK-TO-LEAD"]
    assert len(rework) == 1
    r = rework[0]
    assert r["start"] == "2026-10-29T23:10"
    assert r["end"] == ""
    assert r["note"] == ("NOTE: R6 rework goes back through the request lead which resumes the same "
                         "change-reviewer (catalog 2a84a60 built)")


def test_calibrate_load_slices_has_open_rework_row(calibrate):
    rows = [s for s in calibrate.load_slices() if s[0] == "REWORK-TO-LEAD"]
    assert len(rows) == 1
    # An empty end means open-ended: load_slices maps it to 1e18.
    assert rows[0][2] == 1e18


@integration
@pytest.mark.parametrize("name,ignored", [
    ("normcost2.out", True),
    ("calibration.csv", True),
    ("effort-curve.txt", True),
    ("calibrate.py", False),
    ("slices.csv", False),
])
def test_gitignore_derived_outputs_only(name, ignored):
    r = subprocess.run(["git", "check-ignore", "-q", f"model/cost-analysis/{name}"],
                       cwd=WORKTREE, capture_output=True, timeout=10)
    assert r.returncode == (0 if ignored else 1), r.stderr
