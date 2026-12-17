# codechi:test zit
"""A --with set's Stage 3 request tells the reviewer which members land with each one, and their tips, so a docs member
describing a code member is judged at the set's tip, not at landing (Orc-Tessera #3927, 2026-11-12: tessera's
docs-r24-vcs-sync bounced twice because its claims about sync's code were false at landing)."""
import json
from unittest.mock import patch

import pytest
from dan.landing.review import requests as stage
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_case


def row(rec):
    return {"stage": 3, "wo": rec["wo"], "zone": rec["zone"], "feature": rec["wo"], "tip": rec["tip"],
            "reviewers": {"Kong": "pending"}, "commits": {}, "seen": {}, "requested": "t", "state": "pending"}


def recs():
    return [{"wo": "agent-sync", "zone": "sync", "tip": "35c979dc" + "0" * 32},
            {"wo": "docs-sync", "zone": "orc", "tip": "db598cab" + "0" * 32}]


def requested(team, ports, records, refs):
    """queue_stage3 over records with stage3_record faked and these landed refs: Kong's requests and their text."""
    with patch.object(stage, "stage3_record", side_effect=lambda t, rec, **kw: row(rec)), \
            patch.object(stage, "landed_refs", return_value=refs):
        requests = stage.queue_stage3(team, records, {"wo": "agent-sync"}, "now", ports=ports)
        return requests["Kong"], stage.stage3_request(team, requests["Kong"], ports=ports)


def test_a_set_member_names_the_others_and_their_tips_and_how_to_file_on_any_member(shared_files):
    # D390 (Orc-Moot #4078): Kong read a passed member wrong with the set and had no way to record it before landing.
    team, ports = review_case(shared_files)
    requests, text = requested(team, ports, recs(), ["refs/heads/landing", "refs/heads/integration"])
    docs = next(r for r in requests if r["wo"] == "docs-sync")
    assert docs["with"] == [{"wo": "agent-sync", "zone": "sync", "tip": "35c979dc" + "0" * 32}], docs["with"]
    saved = json.loads(shared_files.read_text(team.dir / "reviews" / "docs-sync.json"))
    assert saved["with"][0]["wo"] == "agent-sync"
    assert "It lands in one step with agent-sync (zone sync, tip 35c979dc00)" in text, text
    assert "judge what it says about their code at their tips, not at landing" in text
    whole = f"log --no-merges -p {'db598cab' + '0' * 32} {'35c979dc' + '0' * 32} --not refs/heads/landing"
    assert whole in text, text
    assert "A finding may name any member of the set, with that member's --wo and --zone" in text, text
    assert "`reviewed docs-sync` then sends the whole set back" in text, text
    assert "holds its verdict already and takes no `reviewed`" in text, text


def test_a_lone_work_order_gets_no_set_and_judges_its_own_changes(shared_files):
    # Orc-Tessera #3932: docs-extract-vcs bounced for "reverting" sync.md, which landed after its tree's last merge.
    team, ports = review_case(shared_files)
    requests, text = requested(team, ports, recs()[:1], ["refs/heads/landing"])
    assert "with" not in requests[0]
    assert "lands in one step" not in text
    assert "`git diff landing...<tip>` (from its merge base)" in text, text
    assert "never a two-dot diff of the tip against landing" in text, text


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, stage, 'now')
