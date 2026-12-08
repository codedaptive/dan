"""The v5.5 seat command contract."""
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "integration"))
from quiet_seed import quiet_seed

setup = importlib.import_module("land-v55-setup")

ROOT = Path(__file__).resolve().parents[3]
cl = setup.load_entry("cl_v55_seat")
import codeteam_jj as jj


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout


def build_seed(repo: Path) -> None:
    repo.mkdir()
    with patch.dict(os.environ, {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}):
        git(repo, "init", "-q", "-b", "main")
        quiet_seed(repo)
        (repo / "app").mkdir()
        (repo / "app" / "a.txt").write_text("original\n")
        git(repo, "add", ".")
        git(repo, "-c", "user.name=fixture", "-c", "user.email=fixture@local", "commit", "-qm", "initial")
        git(repo, "branch", "integration")


# No request worktree or jj metadata is shared between cases.
SEED = tempfile.TemporaryDirectory(prefix="land-v55-seat-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"
build_seed(SEED_REPO)


@pytest.fixture
def case_path():
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as tmp:
        yield Path(tmp)


@pytest.fixture
def seat(case_path, monkeypatch):
    tmp_path = case_path
    repo = tmp_path / "repo"
    shutil.copytree(SEED_REPO, repo)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(home / "gitconfig"))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        '[land]\nv55 = true\nseed_index = false\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    team = cl.Team(manifest)
    (repo / ".jj").mkdir()
    calls = []
    answers = {}
    failures = {}

    def fake(argv, *, cwd, env, capture_output, text, stdin):
        args = tuple(argv[3:])
        calls.append((args, cwd, env["JJ_CONFIG"], Path(env["JJ_CONFIG"]).is_file()))
        stdout, stderr = answers.get(args, ("", ""))
        if args == ("--version",):
            stdout = "jj 0.47.1\n"
        if args[:2] == ("workspace", "remove") and not failures.get(args):
            # A removed request folder is gone, as after the real removal; a failing removal leaves it in place.
            shutil.rmtree(team.root / "wo" / "app" / args[2].removeprefix("rwt-"), ignore_errors=True)
        return SimpleNamespace(returncode=failures.get(args, 0), stdout=stdout, stderr=stderr)

    monkeypatch.setattr(jj, "subprocess", SimpleNamespace(run=fake, DEVNULL=subprocess.DEVNULL))
    return SimpleNamespace(team=team, calls=calls, answers=answers, failures=failures, manifest=manifest)


def request(seat, name="w", joined=False):
    team = seat.team
    tree = team.root / "wo" / "app" / name
    tree.parent.mkdir(parents=True, exist_ok=True)
    git(team.repo, "worktree", "add", "-q", "--detach", str(tree), "main")
    rec = {"wo": name, "zone": "app", "tree": str(tree), "workspace": f"rwt-{name}",
           "bookmark": "zone/app", "paths": ["app"]}
    if joined:
        rec["joined"] = "earlier"
    team.save_wo(rec)
    return rec


def zone_folder(seat):
    path = seat.team.root / "zwt" / "app"
    path.mkdir(parents=True)
    # A zone folder is made on its zone's branch, which zone_folder_paths reads the zone's tree from.
    git(seat.team.repo, "branch", "zone/app", "main")
    return path


def check_calls(seat):
    assert seat.calls
    assert all(cfg == str(seat.team.dir / "jj-config.toml") and existed
               for _, _, cfg, existed in seat.calls)


def answer_log(seat, rev, template, output):
    seat.answers[("log", "--no-graph", "-r", rev, "-T", template)] = (output, "")


def approval(seat, commit="oldcommit"):
    directory = seat.team.dir / "approvals"
    directory.mkdir(exist_ok=True)
    path = directory / "fullchange.json"
    path.write_text(json.dumps({"change_id": "fullchange", "commit_id": commit, "approved": "earlier",
                                "how": "review", "previous": None}))
    return path


def zone_approval(seat, commit="oldcommit"):
    """A zone's approval as approve writes it: approvals/<commit>.json under zone app."""
    directory = seat.team.dir / "approvals"
    directory.mkdir(exist_ok=True)
    path = directory / f"{commit}.json"
    path.write_text(json.dumps({"commit_id": commit, "zone": "app", "approved": "2026-11-23T10:00:00+00:00",
                                "how": "review", "previous": None}))
    return path


def squash_out(seat):
    """Zone app's squash out: fullchange, at currentcommit."""
    zone_folder(seat)
    (seat.team.repo / ".jj" / "codeteam-squash-zone%2Fapp").write_text("fullchange\n")
    seat.answers[place_read("fullchange")] = ("currentcommit current\n", "")
    answer_log(seat, "fullchange", 'change_id ++ " " ++ commit_id ++ "\\n"', "fullchange currentcommit\n")


def place_read(change):
    # The one jj log that rework and squash_out make to place a squash's commits against main.
    return ("log", "--no-graph", "-r", f"change_id({change})", "-T",
            'commit_id ++ " " ++ if(self.contained_in("::main"), "published", '
            'if(self.contained_in("main::"), "current", "behind")) ++ "\\n"')


def resolve(seat):
    answer_log(seat, "X", 'change_id ++ " " ++ commit_id ++ "\\n"', "fullchange currentcommit\n")


def invoke(fn, team, args):
    try:
        fn(team, SimpleNamespace(**args))
    except SystemExit as exc:
        return exc.code
    return 0


@pytest.mark.parametrize("name,args", [
    ("join", {"wo": "w"}), ("zit", {"zone": "app"}),
    ("squash", {"zone": "app", "message": None}),
    ("show", {"change": "X", "since_approval": False}),
    ("approve", {"change": "X", "commit": None}), ("would_merge", {"change": "X"}),
])
def test_switch_off_refuses_each_command(seat, capsys, name, args):
    seat.team.v55 = False
    assert invoke(getattr(cl, "cmd_" + name), seat.team, args) == 5
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == f"{name.replace('_', '-')} needs [land] v55\n"
    assert seat.calls == []
    assert not (seat.team.dir / "jj-config.toml").exists()


@pytest.mark.parametrize(
    "moved, conflicted, code, output",
    [
        (False, False, 0, "joined w: zone/app\n"),
        (True, False, 3, "moved w: rebased onto zone/app; run the request's tests again, then join again\n"),
        (False, True, 2, "conflicted w: resolve, test, join again\n  badcommit app/a.txt, app/b.txt\n"),
        (True, True, 2, "moved w: rebased onto zone/app with conflicts; resolve, test, join again\n  badcommit app/a.txt, app/b.txt\n"),
    ],
    ids=["joined", "moved", "conflicted", "moved-conflicted"],
)
def test_join_result(seat, capsys, moved, conflicted, code, output):
    rec = request(seat)
    # The request holds a commit the zone lacks; an empty `zone..request` is joined as it stands.
    answer_log(seat, "zone/app..@-", 'commit_id ++ "\\n"', "reqcommit\n")
    if moved:
        answer_log(seat, "@-..zone/app", 'commit_id ++ "\\n"', "othercommit\n")
    if conflicted:
        answer_log(seat, "zone/app..@-", 'if(conflict, commit_id ++ "\\n")', "badcommit\n")
        seat.answers[("resolve", "--list", "-r", "badcommit")] = ("app/a.txt  2-sided conflict\napp/b.txt  2-sided conflict\n", "")
    assert invoke(cl.cmd_join, seat.team, {"wo": "w"}) == code
    assert capsys.readouterr() == (output, "")
    if moved:
        assert (("rebase", "-b", "@-", "-o", "zone/app"), rec["tree"]) in [(a, c) for a, c, _, _ in seat.calls]
    if moved and conflicted:
        assert not any(a[:2] == ("bookmark", "move") for a, _, _, _ in seat.calls)
    if not moved and not conflicted:
        assert (("bookmark", "move", "zone/app", "--to", "@-"), rec["tree"]) in [(a, c) for a, c, _, _ in seat.calls]
        assert not Path(rec["tree"]).exists()
        assert not seat.team.wo_file("w").exists()
        retired = json.loads((seat.team.dir / "wo" / "w.retired.json").read_text())
        assert retired["joined"]
        assert retired["removed_by"] == "join"
    else:
        assert "joined" not in seat.team.wo("w")
    check_calls(seat)


def test_join_refuses_uncommitted_sparse_changes(seat, capsys):
    rec = request(seat)
    (Path(rec["tree"]) / "app" / "a.txt").write_text("changed\n")
    assert invoke(cl.cmd_join, seat.team, {"wo": "w"}) == 5
    assert capsys.readouterr() == ("", f"join w: uncommitted changes in {rec['tree']}; commit them (jj commit) first\n M app/a.txt\n")
    assert seat.calls == []


def test_join_refuses_non_request(seat, capsys):
    seat.team.save_wo({"wo": "w", "zone": "app"})
    assert invoke(cl.cmd_join, seat.team, {"wo": "w"}) == 5
    assert capsys.readouterr() == ("", "w is not a request folder\n")
    assert seat.calls == []


def zone_steps(seat, monkeypatch, folder, ok):
    """zit's zone integration step for app in folder, run with the integration environment, passing when ok."""
    steps = [("integration", "fake test")]
    monkeypatch.setattr(cl, "zone_tests", lambda team, tree, zone, cls, group: steps if (team, tree, zone, cls, group) == (seat.team, folder, "app", "post", "integration") else pytest.fail("wrong zone test arguments"))
    monkeypatch.setattr(cl, "run_steps", lambda tree, actual, env, **kwargs: (ok, ["integration result"]) if tree == folder and actual == steps and env == cl.team_env(seat.team, "integration") else pytest.fail("wrong run arguments"))


@pytest.mark.parametrize("ok,expected", [(True, "PASS"), (False, "FAIL")])
def test_zit_runs_zone_steps_and_removes_only_on_pass(seat, capsys, monkeypatch, ok, expected):
    folder = zone_folder(seat)
    request(seat, joined=True)
    request(seat, name="unjoined")
    zone_steps(seat, monkeypatch, folder, ok)
    assert invoke(cl.cmd_zit, seat.team, {"zone": "app"}) == (0 if ok else 3)
    output = "integration result\n" + ("removed request folder w (rwt-w)\n" if ok else "") + f"zit app: {expected}\n"
    assert capsys.readouterr() == (output, "")
    assert (("new", "zone/app"), str(folder)) in [(a, c) for a, c, _, _ in seat.calls]
    assert (("workspace", "remove", "rwt-w"), str(seat.team.repo)) in [(a, c) for a, c, _, _ in seat.calls] if ok else not any(a[:2] == ("workspace", "remove") for a, _, _, _ in seat.calls)
    assert seat.team.wo_file("unjoined").exists()
    assert seat.team.wo_file("w").exists() is (not ok)
    if ok:
        retired = json.loads((seat.team.dir / "wo" / "w.retired.json").read_text())
        assert retired["removed_by"] == "zit"
        assert retired["retired"]
    check_calls(seat)


def test_zit_pass_keeps_dirty_joined_request(seat, capsys, monkeypatch):
    folder = zone_folder(seat)
    rec = request(seat, joined=True)
    (Path(rec["tree"]) / "app" / "a.txt").write_text("changed\n")
    zone_steps(seat, monkeypatch, folder, True)
    assert invoke(cl.cmd_zit, seat.team, {"zone": "app"}) == 0
    assert capsys.readouterr() == (f"integration result\nkept w: uncommitted changes in {rec['tree']}\nzit app: PASS\n", "")
    assert seat.team.wo("w") == rec
    assert not (seat.team.dir / "wo" / "w.retired.json").exists()
    assert not any(a[:2] == ("workspace", "remove") for a, _, _, _ in seat.calls)
    check_calls(seat)


@pytest.mark.parametrize("files,first", [
    ([], None),
    (["app/tests/test_a.py", "app/tests/unit/test_b.py"], None),
    (["app/tests/validation/test_v.py"], None),
    (["app/tests/integration/test_z.py", "app/tests/integration/test_a.py"], "app/tests/integration/test_a.py"),
], ids=["none", "unit-only", "validation-only", "integration"])
def test_zit_without_steps_passes(seat, capsys, files, first):
    zone_folder(seat)
    seat.answers[("--ignore-working-copy", "file", "list", "-r", "@")] = ("\n".join(files), "")
    code = invoke(cl.cmd_zit, seat.team, {"zone": "app"})
    output = capsys.readouterr()
    if first:
        assert code != 0
        assert (f"zit app: FAIL: holds test file {first} and selects no zone check; "
                "the zone needs a zone check for its tests") in output.out
        assert "zit app: PASS" not in output.out
    else:
        assert code == 0
        assert output == ("zit app: no zone integration tests\nzit app: PASS\n", "")
    check_calls(seat)


def test_zit_makes_missing_zone_folder(seat, capsys, monkeypatch):
    folder = seat.team.root / "zwt" / "app"
    fake_run = jj.subprocess.run

    def run(argv, **kwargs):
        result = fake_run(argv, **kwargs)
        if tuple(argv[3:5]) == ("workspace", "add"):
            Path(argv[5]).mkdir()
        return result

    monkeypatch.setattr(jj, "subprocess", SimpleNamespace(run=run, DEVNULL=subprocess.DEVNULL))
    monkeypatch.setattr(cl, "zone_tests", lambda *args, **kwargs: [])
    repo = seat.team.repo
    # integration moves past main, so a bookmark cut at integration instead of the base would differ from main.
    other = git(repo, "-c", "user.name=fixture", "-c", "user.email=fixture@local",
                "commit-tree", "main^{tree}", "-p", "main", "-m", "other").strip()
    git(repo, "update-ref", "refs/heads/integration", other)
    assert subprocess.run(["git", "rev-parse", "-q", "--verify", "refs/heads/zone/app"], cwd=repo).returncode
    assert not folder.exists()
    assert invoke(cl.cmd_zit, seat.team, {"zone": "app"}) == 0
    assert capsys.readouterr().out.endswith("zit app: PASS\n")
    assert git(repo, "rev-parse", "zone/app") == git(repo, "rev-parse", "main")
    commands = [(args, cwd) for args, cwd, _, _ in seat.calls]
    add = (("workspace", "add", str(folder), "--name", "zwt-app", "-r", "zone/app", "--sparse-patterns", "empty"), str(seat.team.repo))
    assert commands.index(add) < commands.index((("new", "zone/app"), str(folder)))
    check_calls(seat)


@pytest.mark.parametrize("out,conflicted", [(False, False), (False, True), (True, False), (True, True)])
def test_squash_selects_squash_or_rework_and_reports_conflict(seat, capsys, out, conflicted):
    folder = zone_folder(seat)
    if out:
        (seat.team.repo / ".jj" / "codeteam-squash-zone%2Fapp").write_text("oldchange\n")
        seat.answers[place_read("oldchange")] = ("oldcommit current\n", "")
        answer_log(seat, "oldchange..zone/app", 'commit_id ++ "\\n"', "commit\n")
        answer_log(seat, "@-", 'change_id ++ "\\n"', "oldchange\n")
        rev = "oldchange"
    else:
        answer_log(seat, "main..zone/app", 'commit_id ++ "\\n"', "commit\n")
        answer_log(seat, "zone/app", 'commit_id ++ "\\n"', "tipcommit\n")
        seat.answers[("new", "main", "--no-edit", "-m", "squash zone/app")] = ("", "Created new commit trial description\n")
        rev = "trial"
    answer_log(seat, rev, 'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"',
               "fullchange commit123 " + ("conflicted" if conflicted else "clean") + "\n")
    assert invoke(cl.cmd_squash, seat.team, {"zone": "app", "message": None}) == (2 if conflicted else 0)
    assert capsys.readouterr() == (f"{'rework' if out else 'squash'} fullchange commit123{' conflicted' if conflicted else ''}\n", "")
    commands = [(a, c) for a, c, _, _ in seat.calls]
    expected = ([("squash", "--from", "oldchange..zone/app", "--into", rev, "-u")] if out else FIRST_SQUASH_STEPS)
    steps = [commands.index((step, str(folder))) for step in expected]
    assert steps == sorted(steps)
    check_calls(seat)


# The jj steps of a first squash (no squash out): built from copies, the zone moved sideways onto it, and the
# originals abandoned unless they are a working copy or its ancestor.
FIRST_SQUASH_STEPS = [("duplicate", "main..zone/app", "--onto", "trial"),
                      ("squash", "--from", "trial+::", "--into", "trial", "-u"),
                      ("bookmark", "set", "zone/app", "-r", "trial", "--allow-backwards"),
                      ("abandon", "--retain-bookmarks", "(main..tipcommit) ~ ::working_copies()")]


def test_squash_replaces_published_record_with_new_squash(seat, capsys):
    folder = zone_folder(seat)
    state = seat.team.repo / ".jj" / "codeteam-squash-zone%2Fapp"
    state.write_text("oldchange\n")
    seat.answers[place_read("oldchange")] = ("oldcommit published\n", "")
    answer_log(seat, "main..zone/app", 'commit_id ++ "\\n"', "commit\n")
    answer_log(seat, "zone/app", 'commit_id ++ "\\n"', "tipcommit\n")
    seat.answers[("new", "main", "--no-edit", "-m", "squash zone/app")] = ("", "Created new commit trial description\n")
    answer_log(seat, "trial", 'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"',
               "fullchange commit123 clean\n")

    assert invoke(cl.cmd_squash, seat.team, {"zone": "app", "message": None}) == 0
    assert capsys.readouterr() == ("squash fullchange commit123\n", "")
    commands = [(a, c) for a, c, _, _ in seat.calls]
    assert (place_read("oldchange"), str(folder)) in commands
    assert (("new", "main", "--no-edit", "-m", "squash zone/app"), str(folder)) in commands
    steps = [commands.index((step, str(folder))) for step in FIRST_SQUASH_STEPS]
    assert steps == sorted(steps)
    assert not any(a[:3] == ("squash", "--from", "oldchange..zone/app") for a, _, _, _ in seat.calls)
    assert state.read_text() == "fullchange\n"
    check_calls(seat)


def test_show_whole_outputs_diff(seat, capsys):
    resolve(seat)
    seat.answers[("show", "currentcommit")] = ("diff line\n", "")
    assert invoke(cl.cmd_show, seat.team, {"change": "X", "since_approval": False}) == 0
    assert capsys.readouterr() == ("diff line\n", "")
    assert (("show", "currentcommit"), str(seat.team.repo)) in [(a, c) for a, c, _, _ in seat.calls]
    check_calls(seat)


def test_show_since_approval_uses_recorded_commit(seat, capsys):
    resolve(seat)
    squash_out(seat)
    zone_approval(seat)
    seat.answers[("interdiff", "--from", "oldcommit", "--to", "currentcommit")] = ("review diff\n", "")
    assert invoke(cl.cmd_show, seat.team, {"change": "X", "since_approval": True}) == 0
    assert capsys.readouterr() == ("review diff\n", "")
    assert (("interdiff", "--from", "oldcommit", "--to", "currentcommit"), str(seat.team.repo)) in [(a, c) for a, c, _, _ in seat.calls]
    check_calls(seat)


def test_approve_matching_commit_records_review(seat, capsys):
    resolve(seat)
    squash_out(seat)
    assert invoke(cl.cmd_approve, seat.team, {"change": "X", "commit": "currentcommit"}) == 0
    assert capsys.readouterr() == ("approved fullchange currentcommit\n", "")
    rec = json.loads((seat.team.dir / "approvals" / "currentcommit.json").read_text())
    assert {k: rec[k] for k in ("commit_id", "zone", "how", "previous")} == {"commit_id": "currentcommit", "zone": "app", "how": "review", "previous": None}
    assert "change_id" not in rec
    assert rec["approved"]
    check_calls(seat)


def test_approve_mismatched_commit_refuses(seat, capsys):
    resolve(seat)
    squash_out(seat)
    assert invoke(cl.cmd_approve, seat.team, {"change": "X", "commit": "wrong"}) == 5
    assert capsys.readouterr() == ("", "approve X: it is at currentcommit, not wrong; review it again\n")
    assert not (seat.team.dir / "approvals").exists()
    check_calls(seat)


def test_approve_rerecords_empty_interdiff(seat, capsys):
    resolve(seat)
    squash_out(seat)
    path = zone_approval(seat)
    assert invoke(cl.cmd_approve, seat.team, {"change": "X", "commit": None}) == 0
    assert capsys.readouterr() == ("re-recorded fullchange currentcommit (no change since oldcommit)\n", "")
    rec = json.loads((seat.team.dir / "approvals" / "currentcommit.json").read_text())
    assert {k: rec[k] for k in ("commit_id", "zone", "how", "previous")} == {"commit_id": "currentcommit", "zone": "app", "how": "re-record", "previous": "oldcommit"}
    assert rec["approved"]
    assert not path.exists()
    assert (("interdiff", "--from", "oldcommit", "--to", "currentcommit"), str(seat.team.repo)) in [(a, c) for a, c, _, _ in seat.calls]
    check_calls(seat)


def test_approve_refuses_nonempty_interdiff_without_writing(seat, capsys):
    resolve(seat)
    squash_out(seat)
    path = zone_approval(seat)
    before = path.read_bytes()
    seat.answers[("interdiff", "--from", "oldcommit", "--to", "currentcommit")] = ("changed\n", "")
    assert invoke(cl.cmd_approve, seat.team, {"change": "X", "commit": None}) == 3
    assert capsys.readouterr() == ("", "approve X: changed since its approval at oldcommit; review show --since-approval, then approve X currentcommit\n")
    assert path.read_bytes() == before
    check_calls(seat)


def test_approve_unchanged_commit_does_not_write(seat, capsys):
    resolve(seat)
    squash_out(seat)
    # An old-form approval (keyed by change ID, no zone) still holds at its own commit.
    path = approval(seat, "currentcommit")
    before = path.read_bytes()
    assert invoke(cl.cmd_approve, seat.team, {"change": "X", "commit": None}) == 0
    assert capsys.readouterr() == ("approved fullchange currentcommit (unchanged)\n", "")
    assert path.read_bytes() == before
    assert not any(a[0] == "interdiff" for a, _, _, _ in seat.calls)
    check_calls(seat)


def test_approve_without_record_refuses(seat, capsys):
    resolve(seat)
    squash_out(seat)
    assert invoke(cl.cmd_approve, seat.team, {"change": "X", "commit": None}) == 5
    assert capsys.readouterr() == ("", "approve X: no approval recorded; review it and approve X <commit>\n")
    check_calls(seat)


def current_is_itself(monkeypatch):
    # The seat's word IDs are no real commit IDs, which codeteam_jj.current_commit refuses before any jj call.
    monkeypatch.setattr(jj, "current_commit", lambda tree, commit, **kwargs: ("X", commit))


@pytest.mark.parametrize("conflicted", [False, True])
def test_would_merge_abandons_trial_without_moving_bookmark(seat, capsys, monkeypatch, conflicted):
    resolve(seat)
    current_is_itself(monkeypatch)
    seat.answers[("new", "integration", "currentcommit", "--no-edit", "-m", "would-merge check X")] = ("", "Created new commit trial description\n")
    answer_log(seat, "trial", 'if(conflict, "conflicted", "clean") ++ "\\n"', "conflicted\n" if conflicted else "clean\n")
    seat.answers[("resolve", "--list", "-r", "trial")] = ("app/a.txt  2-sided conflict\n", "")
    assert invoke(cl.cmd_would_merge, seat.team, {"change": "X"}) == (2 if conflicted else 0)
    assert capsys.readouterr() == ("would-merge X: conflicted\n  app/a.txt\n" if conflicted else "would-merge X: clean\n", "")
    commands = [(a, c) for a, c, _, _ in seat.calls]
    assert (("new", "integration", "currentcommit", "--no-edit", "-m", "would-merge check X"), str(seat.team.repo)) in commands
    assert (("abandon", "trial"), str(seat.team.repo)) in commands
    assert not any(a[:2] == ("bookmark", "move") or a[:2] == ("bookmark", "set") for a, _, _, _ in seat.calls)
    check_calls(seat)


def test_would_merge_reports_jj_failure(seat, capsys, monkeypatch):
    resolve(seat)
    current_is_itself(monkeypatch)
    args = ("new", "integration", "currentcommit", "--no-edit", "-m", "would-merge check X")
    seat.failures[args] = 7
    seat.answers[args] = ("", "fixture failure\n")
    assert invoke(cl.cmd_would_merge, seat.team, {"change": "X"}) == 1
    assert capsys.readouterr() == ("", "would-merge X: jj new integration exited 7: fixture failure\n")
    assert not any(a[0] == "abandon" for a, _, _, _ in seat.calls)
    check_calls(seat)


def test_main_dispatches_would_merge(seat, capsys, monkeypatch):
    resolve(seat)
    current_is_itself(monkeypatch)
    seat.answers[("new", "integration", "currentcommit", "--no-edit", "-m", "would-merge check X")] = ("", "Created new commit trial description\n")
    answer_log(seat, "trial", 'if(conflict, "conflicted", "clean") ++ "\\n"', "clean\n")
    try:
        result = cl.main([str(seat.manifest), "would-merge", "X"])
    except SystemExit as exc:
        result = exc.code
    assert result in (None, 0)
    assert capsys.readouterr() == ("would-merge X: clean\n", "")
    check_calls(seat)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
