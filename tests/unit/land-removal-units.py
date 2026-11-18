#!/opt/homebrew/bin/python3 -u
"""Unit tests of landing decisions: run_steps waits for every job without a limit and fails a hung one, and a public
API or security change queues for review before it lands."""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

# Restart markers and stage admissions live beside the queue; keep them out of the checkout.
os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")

HOME = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl", str(HOME / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader("cl", loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)

# These stage fixtures represent teams that have already moved over.
cl.v54_unmoved = Mock(return_value=False)


def test_runner_waits_for_every_job_without_a_limit() -> None:
    jobs = [Mock(returncode=0), Mock(returncode=1), Mock(returncode=0)]
    jobs[0].communicate.return_value = ("checked",)
    jobs[1].communicate.return_value = ("wrong answer",)
    jobs[2].communicate.return_value = ("tested",)
    with patch.object(cl.subprocess, "Popen", side_effect=jobs) as start, \
            patch.object(cl.time, "time", return_value=100):
        ok, lines = cl.run_steps(Path("tree"), [("type check", "check"), ("tests A", "a"), ("tests B", "b")], {})
    assert ok is False
    assert lines == ["PASS type check (0 s)", "FAIL tests A (0 s)", "  | wrong answer", "PASS tests B (0 s)"]
    assert [call.args[0] for call in start.call_args_list] == ["check", "a", "b"]
    for job in jobs:
        job.communicate.assert_called_once_with()
        job.kill.assert_not_called()
        job.terminate.assert_not_called()


def test_public_api_and_security_changes_queue_for_review() -> None:
    with tempfile.TemporaryDirectory(prefix="land-submit-unit-") as tmp:
        directory = Path(tmp)
        (directory / "queue").mkdir()
        (directory / "reviews").mkdir()
        rec = {"wo": "api", "zone": "orc", "tree": "tree"}
        team = SimpleNamespace(dir=directory, repo=Path("repo"), integration="integration", landing="landing", m={"assistants": [{"name": "Perkins"}]}, cfg={}, manifest=Path("team.toml"), wo=lambda wo: rec,
                               zones={}, c=lambda key, default: ["A/auth/*"] if key == "security_paths" else default, save_wo=Mock(), notify=Mock(), v55=False)
        with contextlib.ExitStack() as stack:
            collaborators = {"entry_path": None, "check_work_order": ["A/auth/store.rs"], "current_units": True,
                             "changed_files": ["A/auth/store.rs"], "reach": ["A", "B"],
                             "check_integration": ["A", "B"], "interface_changes": {"open": ["B"]},
                             "api_delta": {"removed": ["fn open"], "changed": [], "added": []},
                             "now": "queued-time", "tag_wo": None, "carried_check": None,
                             "git": SimpleNamespace(returncode=0)}
            for name, result in collaborators.items():
                stack.enter_context(patch.object(cl, name, return_value=result))
            stack.enter_context(patch.object(cl, "out", side_effect=lambda repo, *a: "A/auth/store.rs" if a[0] == "diff-tree" else "tip"))
            refuse = stack.enter_context(patch.object(cl, "refuse_request_folder"))
            v54 = stack.enter_context(patch.object(cl, "v54_orc_refusal", return_value=None))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            cl.cmd_land(team, SimpleNamespace(wo="api", with_=[], untested=False))
        entry = json.loads(next((directory / "queue").iterdir()).read_text())
        assert entry == {"wos": ["api"], "wo": "api", "tip": "tip", "base": "tip", "zones": ["A", "B"],
                         "queued": "queued-time", "state": "waiting", "review": "pending",
                         "integration": "owed", "files": ["A/auth/store.rs"]}
        assert rec["api"]["removed"] == ["fn open"]
        assert not {"blocking", "perkins", "review"} & rec.keys()
        assert [call.args[1] for call in team.notify.call_args_list] == ["NOTE", "REQUEST"]
        assert [call.args[0] for call in team.notify.call_args_list] == ["Coord-B", "Kong"]
        assert [call.args[0] for call in refuse.call_args_list] == [rec]
        v54.assert_called_once_with(team, ["api"])


def test_hung_job_fails_even_with_a_success_exit() -> None:
    job = Mock(returncode=0)
    job.communicate.return_value = ("progress\nzone-test: HUNG\n",)
    with patch.object(cl.subprocess, "Popen", return_value=job), patch.object(cl.time, "time", return_value=0):
        ok, lines = cl.run_steps("tree", [("tests A", "test")], {})
    assert ok is False
    assert lines == ["HUNG tests A (0 s)", "  | progress", "  | zone-test: HUNG"]


if __name__ == "__main__":
    failed = 0
    for test in (test_runner_waits_for_every_job_without_a_limit,
                 test_public_api_and_security_changes_queue_for_review, test_hung_job_fails_even_with_a_success_exit):
        if len(sys.argv) > 1 and test.__name__ not in sys.argv[1:]:
            continue
        try:
            test()
            print(f"  PASS {test.__name__}")
        except Exception as exc:
            print(f"  FAIL {test.__name__}: {type(exc).__name__}: {exc}")
            failed += 1
    print(f"{failed} failed" if failed else "all passed")
    sys.exit(1 if failed else 0)
