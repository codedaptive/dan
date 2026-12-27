#!/opt/homebrew/bin/python3 -u
# codechi:test zit
"""The slow-compile survey names as new only what is new to the code: a site in a file changed since the last survey
that was not over the line then, or one over the line in two surveys running, reported once (Orc-Moot #3929,
2026-11-12: sites in untouched files crossed 100 ms on alternate runs and came back as 'new' each time)."""
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.landing.validation import survey as rules
from dan.testing.landing_jobs import isolate
from dan.testing.validation import validation_inputs

HPKE = ["pkg/ConvergenceKit/Tests/SecretSyncCryptoAdversarialTests.swift", 42,
        "instance method 'hpkeMalformedAndCrossRoleInputsReject()'", 869]
EXPR = ["pkg/A/Sources/A/x.swift", 7, "expression", 150]


@pytest.mark.parametrize("current,previous,reported,changed,seen,expected", [
    pytest.param([HPKE], [], set(), set(), set(), [], id="untouched"),
    pytest.param([HPKE], [], set(), None, set(), [], id="unknown-changes"),
    pytest.param([HPKE], [], set(), {HPKE[0]}, set(), [HPKE], id="changed-new"),
    pytest.param([[HPKE[0], 44, HPKE[2], 900]], [HPKE], {rules.slow_site(*HPKE[:3])},
                 {HPKE[0]}, set(), [], id="changed-moved"),
    pytest.param([HPKE], [], set(), {HPKE[0]}, {rules.slow_site(*HPKE[:3])}, [], id="previously-seen"),
    pytest.param([EXPR], [EXPR], set(), set(), set(), [EXPR], id="twice-new"),
    pytest.param([EXPR], [EXPR], {rules.slow_site(*EXPR[:3])}, set(), set(), [], id="twice-reported"),
])
def test_slow_new(current, previous, reported, changed, seen, expected):
    assert rules.slow_new(current, previous, reported, changed=changed, seen=seen) == expected


def test_seen_sites_carry_from_survey_to_survey():
    team = FakeTeam()
    survey(team, [HPKE], changed=[])                   # seen, file unchanged: not new
    survey(team, [], changed=[])                       # not rebuilt this run
    survey(team, [HPKE], changed=[HPKE[0]])            # its file changed: seen before, so not new
    assert team.sent == [], team.sent


class FakeTeam:
    m = {}
    def __init__(self):
        self.ports = validation_inputs(now=lambda: "now", zone_of_file=lambda *_: "ConvergenceKit")
        self.dir = self.repo = self.root = self.ports.root
        self.zones = {"ConvergenceKit": ["pkg/ConvergenceKit"]}
        self.sent = []

    def c(self, key, default):
        return default

    def notify(self, to, kind, text):
        self.sent.append(text)


def survey(team, lines, changed):
    log = "\n".join(f"/home/fixture/landing/mootx01-ee/{p}:{ln}:5: warning: {w} took {ms}ms to type-check"
                    for p, ln, w, ms in lines)
    diff = SimpleNamespace(stdout="\n".join(changed), returncode=0)
    team.ports.git = lambda *args, **kwargs: diff
    with patch.object(rules, "ssh", return_value=SimpleNamespace(stdout=log)):
        rules.slow_report(team.ports, team, {"path": "~/landing/mootx01-ee", "slow_ms": 100}, "c" * 40)


def test_the_first_survey_after_the_old_format_names_nothing_already_listed():
    team = FakeTeam()
    team.ports.files.write_text(team.dir / "slow-compile.json", json.dumps([HPKE]))
    team.ports.files.write_text(team.dir / "validation-results.jsonl", json.dumps({"commit": "b" * 40, "result": "pass"}) + "\n")
    survey(team, [HPKE, EXPR], changed=[])
    assert team.sent == [], team.sent
    saved = json.loads(team.ports.files.read_text(team.dir / "slow-compile.json"))
    assert saved["commit"] == "c" * 40 and len(saved["rows"]) == 2
    survey(team, [HPKE, EXPR], changed=[])            # EXPR over twice running, never reported: new once
    assert len(team.sent) == 1 and "x.swift:7 expression 150ms" in team.sent[0], team.sent
    assert "## New to the code (1)" in team.ports.files.read_text(team.dir / "slow-compile.md")
    survey(team, [HPKE, EXPR], changed=[])
    assert len(team.sent) == 1, team.sent


@pytest.mark.parametrize("where", ["new", "old", "both"])
def test_slow_report_reads_the_selected_log(where, tmp_path):
    team = FakeTeam()
    team.root = Path("/home/user/devlop/team-demo")
    folders = {"new": tmp_path / "devlop/team-demo/creator/land-check-logs", "old": tmp_path / "land-check-logs"}
    for kept, folder in folders.items():
        if where in (kept, "both"):
            folder.mkdir(parents=True)
            (folder / ("c" * 40 + ".log")).write_text(
                f"pkg/{kept}.swift:7:5: warning: expression took 150ms to type-check\n")
    name = "old" if where == "old" else "new"
    line = f"pkg/{name}.swift:7:5: warning: expression took 150ms to type-check"
    output = []

    def ssh(ports, tier, cmd, **kwargs):
        result = subprocess.run(["/bin/sh", "-c", cmd], capture_output=True, text=True,
                                env={**os.environ, "HOME": str(tmp_path)})
        output.append(result.stdout)
        return result

    with patch.object(rules, "ssh", ssh):
        rules.slow_report(team.ports, team, {"path": "~/landing/mootx01-ee", "slow_ms": 100}, "c" * 40)
    assert output == [line + "\n"]
    saved = json.loads(team.ports.files.read_text(team.dir / "slow-compile.json"))
    assert saved["rows"] == [[f"pkg/{name}.swift", 7, "expression", 150]]


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, rules, 'git', 'now')
