"""Queue refusal detection over a patched log read and stat."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.queue_refusals import queue_refusals  # noqa: E402

LAND = Path("/nonexistent-root/land")
NOW = 2_000_000_000.0
CHECKED_OUT = "landing or integration is checked out in /x/integration/c-int; only the landing tool moves them"
LOG = "/nonexistent-root/land/queue-run.log"


@pytest.mark.parametrize(
    "text, mtime, stat_error, read_error, expected, read_expected",
    [
        pytest.param(f"clean_idle: wo1 /x/wo/z/wo1 freed 10 MB\nlanded wo2\n{CHECKED_OUT}\n", NOW - 30,
                     None, None, ["LANDING REFUSED: landing or integration is checked out in /x/integration/c-int; "
                                  "only the landing tool moves them"], [LOG], id="last_line"),
        pytest.param(f"{CHECKED_OUT}\nclean_idle: wo1 /x/wo/z/wo1 freed 10 MB\n", NOW - 30,
                     None, None, [], None, id="only_last_line"),
        pytest.param("", NOW - 30, FileNotFoundError("queue-run.log"), None, [], [], id="missing"),
        pytest.param("", NOW - 30, None, PermissionError("queue-run.log"), [], None, id="unreadable"),
        pytest.param(f"landed wo2\n{CHECKED_OUT}\n\n   \n\t\n", NOW - 30, None, None,
                     ["LANDING REFUSED: landing or integration is checked out in /x/integration/c-int; "
                      "only the landing tool moves them"], None, id="trailing_blank_lines"),
        pytest.param(f"landed wo2\n{CHECKED_OUT}\n", NOW - 61 * 60, None, None, [], [], id="old"),
        pytest.param("landed wo2\nq-17.json: a queue entry without current Stage 2/3 records; run land again for w1\n",
                     NOW - 30, None, None,
                     ["LANDING REFUSED: q-17.json: a queue entry without current Stage 2/3 records; "
                      "run land again for w1"], None, id="missing_stage"),
        pytest.param("landed wo2\nlanding did not move: stale ref; the entry stays queued\n", NOW - 30, None, None,
                     ["LANDING REFUSED: landing did not move: stale ref; the entry stays queued"], None, id="stale"),
        pytest.param("landed wo2\nw2: under [land] v55 orc's work lands as zone orc, not by the git landing: "
                     "wo-cut orc <name>\n", NOW - 30, None, None,
                     ["LANDING REFUSED: w2: under [land] v55 orc's work lands as zone orc, not by the git landing: "
                      "wo-cut orc <name>"], None, id="orc"),
    ],
)
def test_queue_refusals(text, mtime, stat_error, read_error, expected, read_expected):
    statted, read = [], []

    def stat(path, *args, **kwargs):
        statted.append(str(path))
        if stat_error:
            raise stat_error
        return SimpleNamespace(st_mtime=mtime)

    def read_text(path, *args, **kwargs):
        read.append(str(path))
        if read_error:
            raise read_error
        return text

    with patch("pathlib.Path.stat", autospec=True, side_effect=stat), \
            patch("pathlib.Path.read_text", autospec=True, side_effect=read_text):
        found = queue_refusals(LAND, NOW)
    assert statted == [LOG]
    assert found == expected
    if read_expected is not None:
        assert read == read_expected
