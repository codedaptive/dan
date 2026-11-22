#!/opt/homebrew/bin/python3 -u
"""A --with set's Stage 3 request tells the reviewer which members land with each one, and their tips, so a docs member
describing a code member is judged at the set's tip, not at landing (Orc-Tessera #3927, 2026-11-12: tessera's
docs-r24-vcs-sync bounced twice because its claims about sync's code were false at landing)."""
import importlib
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_stage3_set")


class FakeTeam:
    def __init__(self, d):
        self.dir = Path(d)
        self.repo = Path(d) / "repo"
        self.manifest = Path(d) / "t.toml"
        self.landing = "landing"
        for sub in ("wo", "reviews", "queue"):
            (self.dir / sub).mkdir()

    wo_file = cl.Team.wo_file
    save_wo = cl.Team.save_wo


def row(rec):
    return {"stage": 3, "wo": rec["wo"], "zone": rec["zone"], "feature": rec["wo"], "tip": rec["tip"],
            "reviewers": {"Kong": "pending"}, "commits": {}, "seen": {}, "requested": "t", "state": "pending"}


def recs():
    return [{"wo": "agent-sync", "zone": "sync", "tip": "35c979dc" + "0" * 32},
            {"wo": "docs-sync", "zone": "orc", "tip": "db598cab" + "0" * 32}]


def requested(team, records, refs):
    """queue_stage3 over records with stage3_record faked and these landed refs: Kong's requests and their text."""
    with patch.object(cl, "stage3_record", side_effect=lambda t, rec, **kw: row(rec)), \
            patch.object(cl, "landed_refs", return_value=refs):
        requests = cl.queue_stage3(team, records, {"wo": "agent-sync"}, "now")
        return requests["Kong"], cl.stage3_request(team, requests["Kong"])


def test_a_set_member_names_the_others_and_their_tips_and_how_to_file_on_any_member():
    # D390 (Orc-Moot #4078): Kong read a passed member wrong with the set and had no way to record it before landing.
    with tempfile.TemporaryDirectory() as d:
        team = FakeTeam(d)
        requests, text = requested(team, recs(), ["refs/heads/landing", "refs/heads/integration"])
        docs = next(r for r in requests if r["wo"] == "docs-sync")
        assert docs["with"] == [{"wo": "agent-sync", "zone": "sync", "tip": "35c979dc" + "0" * 32}], docs["with"]
        saved = json.loads((team.dir / "reviews" / "docs-sync.json").read_text())
        assert saved["with"][0]["wo"] == "agent-sync"
        assert "It lands in one step with agent-sync (zone sync, tip 35c979dc00)" in text, text
        assert "judge what it says about their code at their tips, not at landing" in text
        whole = f"log --no-merges -p {'db598cab' + '0' * 32} {'35c979dc' + '0' * 32} --not refs/heads/landing"
        assert whole in text, text
        assert "A finding may name any member of the set, with that member's --wo and --zone" in text, text
        assert "`reviewed docs-sync` then sends the whole set back" in text, text
        assert "holds its verdict already and takes no `reviewed`" in text, text


def test_a_lone_work_order_gets_no_set_and_judges_its_own_changes():
    # Orc-Tessera #3932: docs-extract-vcs bounced for "reverting" sync.md, which landed after its tree's last merge.
    with tempfile.TemporaryDirectory() as d:
        team = FakeTeam(d)
        requests, text = requested(team, recs()[:1], ["refs/heads/landing"])
        assert "with" not in requests[0]
        assert "lands in one step" not in text
        assert "`git diff landing...<tip>` (from its merge base)" in text, text
        assert "never a two-dot diff of the tip against landing" in text, text


if __name__ == "__main__":
    test_a_set_member_names_the_others_and_their_tips_and_how_to_file_on_any_member()
    test_a_lone_work_order_gets_no_set_and_judges_its_own_changes()
    print("all passed")
