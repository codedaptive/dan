# codechi:test zit
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

from dan.landing.documents.docs_land import cmd_docs_land
from dan.landing.landing import documentation, membership


@pytest.mark.parametrize(
    "subjects,comment_only,clean,expected,live",
    [
        pytest.param(
            [], True, True,
            "docs-land docs-follow-kzzyyomp: withdrawn, not approved: the request has no commits of its own",
            False, id="no-subjects",
        ),
        pytest.param(
            ["docs: follow squash A", "other change"], True, True,
            "docs-land docs-follow-kzzyyomp: withdrawn, not approved: a commit's subject does not start with `docs: follow squash`",
            False, id="prefix",
        ),
        pytest.param(
            ["docs: follow squash A"], False, True,
            "docs-land docs-follow-kzzyyomp: withdrawn, not approved: the squash is not comment-only",
            False, id="comment-only",
        ),
        pytest.param(
            ["docs: follow squash A"], False, False,
            "docs-land docs-follow-kzzyyomp: withdrawn, not approved: the squash is not comment-only",
            False, id="comment-only-and-merge",
        ),
        pytest.param(
            ["docs: follow squash A"], True, False,
            "docs-land docs-follow-kzzyyomp: withdrawn, not approved: the squash does not merge onto integration cleanly",
            False, id="merge",
        ),
        pytest.param(
            [
                "docs: follow squash kzzyyomptsnlsksvvwwwkmnqznurputp (request fx-guard-path-escapes, fx-hooks-sev3-2026-12-24)",
                "SPEC v5.5 §26 step 1: a published squash is found from the landing records; show's fallback, whole-ID match, --since-approval refused; ADR 2027 (Coord-land #5443)",
                "SPEC v5.5 plan-check judges each saved commit (creator #5425); SPEC-model-routing §2 names check_launch and the real source for a seat with no model (Coord-shared #5429)",
                "herdr-core §10.7 item 3: the handoff layout's one pure home, dan.model.handoff_path (Coord-shared #5292, qztmksno#10)",
                "herdr-core §10.8.3: staff and seats lists, external seats send no say; ADR 2026 (Orc #5287, Coord-shared #5281)",
                "SPEC v5.5 §1 principle 8: the hand-step exception with its folder bound, environment values included; ADR 2025 (hooks #5275, Orc #5277)",
                "herdr-core: central holds no questions and refuses ask/close (§10.8.1), TeamQuestions port (§10.3), agent_role (§10.8.2); shared #5265",
                "herdr-core §10.8.3: the seat-home match ignores case on every volume (hooks #5189)",
                "hooks: guard path escapes closed and sev 3 clean-ups. A path the guard judges now resolves as the kernel walks it (words/kernel_path.py: a symlinked folder is followed before a .. after it), for redirects, tee, cp, rmdir, touch and the glob allow-list (qztmksno#1, sev 2 security). The hand-step lift resolves every word, judges short-option values with leading punctuation (-c+/x, -W-L/x, -/ and -~), and VAR= path values reach check_program, check_test_route and tests_via_jin_refusal (#2, #3, #4). Short-option values are read one way, in zone_guard/short_option_values.py, shared by the lift and the memory reads (#11) (fx-guard-path-escapes). The brace-then-expand_target step has one home, zone_guard/brace_targets.py, and each caller keeps its own failure policy (#5). memory_file_refusal checks for a None session and reads session.home (#6). hooks_hook_inputs builds a real dan.model.team.Session with home (#7). The seat-home match stays case-insensitive, pinned by a row, as herdr-core 10.8.3 says (designer #5194) (#8) (fx-hooks-sev3-2026-12-24). qztmksno#9 dropped by Orc #5283; #10 waits on shared's handoff-layout-home. zit hooks PASS 1840+25. Chose: env path values under a hand-step lift (PATH=$PATH:..., PYTHONPATH=$PWD/x, absolute CARGO_HOME=) are judged as path words and refused outside the walls; the policy question is with the designer (Orc #5276). FIX-FORWARD: lib/dan/hooks/zone_guard/check_command.py:117 sev 3 (hooks) security: an earlier export NAME=/outside; segment never reaches the hand-step lift (export CARGO_TARGET_DIR=/outside; cargo test) FIX-FORWARD: lib/dan/hooks/zone_guard/hand_step_live.py:33 sev 3 (hooks) security: a non-option word with leading punctuation (@/outside/args) is resolved relative to cwd, not as /outside FIX-FORWARD: zone/tests/test_zone_guard_memory_reads.py:1 sev 3 (hooks) test: marked zit but runs on fake ports; move to tests/runtime/integration on LocalFiles or mark it a unit test (jin2 has the same marking)",
            ], True, True,
            "docs-land docs-follow-kzzyyomp: withdrawn, not approved: a commit's subject does not start with `docs: follow squash`",
            True, id="live-docs-follow-kzzyyomp",
        ),
    ],
)
def test_docs_land_refusal(landing_case, monkeypatch, capsys, subjects, comment_only, clean, expected, live):
    ports, team = landing_case
    team.m["land"] = {"enabled": True}
    wo = "docs-follow-kzzyyomp"
    boundary = "d5d3f1de5ada0e1ab59fb9790702abe7a743d757"
    source = "fa3c78cfe58a892ca512f9ad546795286c18499a"
    team.save_wo({"wo": wo, "zone": "orc", "zone_boundary": boundary})
    ports.workflow = SimpleNamespace(
        zit_lock=Mock(side_effect=lambda *args: nullcontext()),
        codeteam_ccwuji=Mock(return_value={"change_id": "change", "commit": "squash"}),
    )
    ports.commit_header = Mock(return_value=(["f287f3d9a"], [f"Wuji-Squash-Of: {source}"]))
    ports.history_git = Mock(side_effect=lambda argv, repo: SimpleNamespace(
        stdout="" if argv[0] == "rev-list" else "\n".join(subjects)
    ))
    ports.history.would_merge = Mock(return_value=SimpleNamespace(clean=clean))
    ports.output = Mock()
    ports.error = Mock()
    ports.docs_queue = Mock()
    comment_check = Mock(return_value=comment_only)
    saved = Mock()
    ready = Mock()
    monkeypatch.setattr(documentation, "comment_only_squash", comment_check)
    monkeypatch.setattr(membership.approval_storage, "save_approval", saved)
    monkeypatch.setattr(membership, "ready_to_builder", ready)

    with pytest.raises(SystemExit) as error:
        cmd_docs_land(ports, team, SimpleNamespace(wo=wo, job=7))

    assert error.value.code == 5
    assert ports.workflow.codeteam_ccwuji.call_args_list == [
        call(["squash", "orc", "--only", wo, "--message=docs: land docs-follow-kzzyyomp"], team.repo),
        call(["withdraw", "orc", "--only", wo], team.repo),
    ]
    saved.assert_not_called()
    ready.assert_not_called()
    assert comment_check.call_count <= 1
    assert ports.history.would_merge.call_count <= 1
    if subjects == ["docs: follow squash A"] and not comment_only:
        ports.history.would_merge.assert_not_called()
    if live:
        ports.history_git.assert_has_calls([
            call(["rev-list", "--merges", "--parents", source, "--not", "f287f3d9a", boundary], team.repo),
            call(["log", "--no-merges", "--format=%s", source, "--not", "f287f3d9a", boundary], team.repo),
        ])
        comment_check.assert_not_called()
        ports.history.would_merge.assert_not_called()
    assert capsys.readouterr().err.splitlines() == [expected]
