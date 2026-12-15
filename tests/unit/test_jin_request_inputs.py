"""Jin 1 selects the same tracked inputs at cut, widen and join."""
from functools import partial

import pytest
from dan.fakes.ccjin import Check, FakeReceiptJin
from dan.fakes.git import FakeGit
from dan.fakes.team import RequestTeam
from dan.landing.checks.inputs import covering_checks
from dan.landing.checks.inventory import ccjin_answer
from dan.landing.folders import checks
from dan.landing.folders.paths import zone_folder_paths
from dan.testing.landing_folders import folder_case
from dan.testing.zone import fake_tree

PAYLOAD = "check-release-payload"
HARNESS = "tools/ce-installer-harness"
SCRIPT = f"{HARNESS}/test-pkg.sh"
DECLARATIONS = f"""
[[check]]
id = "{PAYLOAD}"
level = "unit"
covers = ["src/tools/*.py", "pkg/"]
run = ["bash", "-ec", "cd {HARNESS} && bash test-pkg.sh"]
also = ["tools/release/"]
inputs = ["data/*.json", "no-longer-tracked"]

[[check]]
id = "unrelated"
level = "unit"
covers = ["other/"]
run = ["make", "-C", "elsewhere", "check"]
"""
FILES = {"jin.toml": DECLARATIONS, "src/tools/build.py": "old", "src/other": "", "pkg/manifest": "",
         SCRIPT: "exit 0", f"{HARNESS}/README": "", "tools/release/payload.sh": "", "data/pkg.json": "",
         "other/main": "", "elsewhere/Makefile": ""}


@pytest.fixture
def request_inputs(tmp_path):
    ports = folder_case(tmp_path, find_tool=lambda name: (name, ()))
    team = RequestTeam(ports, tmp_path)
    team.m = {"land": {"root_files": ["jin.toml"]}, "lanes": [{"name": "tooling", "path": "src"}]}
    team.zones = {"tooling": ["src"]}
    ports.receipts = FakeReceiptJin(ports.clock, {PAYLOAD: Check(("src/tools/*.py",), bool),
                                                 "unrelated": Check(("other",), bool)})
    ports.ccjin_answer = partial(ccjin_answer, ports)
    git = FakeGit(ports.clock)
    repo = str(team.repo)
    git.init(repo)
    git.working(repo).files.update({p: content.encode() for p, content in FILES.items()})
    git.stage(repo)
    base = git.commit(repo, "cut")
    ports.history.file_list = lambda folder, rev: list(git.tree(str(folder), rev))
    return ports, team, git, base


@pytest.mark.parametrize("widen", [False, True], ids=["zone-at-cut", "request-at-widen"])
def test_sparse_inputs_follow_the_checked_revision(request_inputs, widen):
    ports, team, git, base = request_inputs
    folder = team.root / ("wo/tooling/w" if widen else "zwt/tooling")
    repo = str(team.repo)
    if widen:
        git.working(repo).files["data/new.json"] = b"new"
        git.stage(repo)
        git.commit(repo, "new input")
    fake_tree(ports.files, folder, {"jin.toml": DECLARATIONS})
    paths = zone_folder_paths(ports, team, "tooling", ["src/other"], at="HEAD" if widen else base,
                              checks_folder=folder)
    assert set(paths) == {"src/other", "jin.toml", "src/tools/build.py", "pkg", HARNESS, "tools/release",
                          "data/pkg.json"} | ({"data/new.json"} if widen else set())
    assert len(paths) == len(set(paths))


def test_lane_ids_and_toml_work_without_inventory(request_inputs):
    ports, team, _, base = request_inputs
    ports.find_tool = lambda name: (None, ())
    team.m["lanes"][0]["jin_checks"] = {"unit": ["unrelated"]}
    ports.files.write_text(team.repo / "jin.toml", DECLARATIONS)
    paths = zone_folder_paths(ports, team, "tooling", at=base, checks_folder=team.repo)
    assert {"elsewhere", "other", HARNESS, "tools/release"} <= set(paths)


def test_jin_two_does_not_use_legacy_inputs(request_inputs):
    ports, team, _, base = request_inputs
    team.m["land"]["jin"] = 2
    ports.files.write_text(team.repo / "jin.toml", DECLARATIONS)
    assert zone_folder_paths(ports, team, "tooling", at=base, checks_folder=team.repo) == ["src", "jin.toml"]
    assert not ports.receipts.calls


@pytest.mark.parametrize("run,expected", [
    ('["make", "-C", "tools/release", "test"]', "tools/release"),
    ('["sh", "-c", "cd ./tools/release && ./test-pkg.sh"]', "tools/release"),
    ('["bash", "tools/release/test-pkg.sh"]', "tools/release/test-pkg.sh"),
    ('{cwd="tools/release", argv=["bash", "test-pkg.sh"]}', "tools/release"),
])
def test_declaration_adds_run_paths_to_resolved_covers(request_inputs, run, expected):
    ports, team, _, _ = request_inputs
    ports.files.write_text(team.repo / "jin.toml", f'[[check]]\nid="{PAYLOAD}"\nrun={run}\ninputs=["payload"]')
    (key, _, paths), = covering_checks(ports, team.repo, ["src/tools/build.py"], {"jin.toml"})
    assert key == PAYLOAD and expected in paths and "payload" in paths and "src/tools/*.py" in paths


@pytest.mark.parametrize("verdict", ["proven", "failed", "unproven", None])
def test_join_refuses_partial_run_directory(request_inputs, monkeypatch, capsys, verdict):
    ports, team, _, base = request_inputs
    fake_tree(ports.files, team.repo, FILES)
    ports.files.remove(team.repo / SCRIPT)
    monkeypatch.setattr(checks, "own_diff_paths", lambda *args: ["src/tools/build.py"])
    rec = dict(tree=str(team.repo), wo="w", base=base)
    with pytest.raises(SystemExit) as refused:
        checks.require_check_inputs(ports, team, rec, {PAYLOAD: verdict} if verdict else None)
    assert refused.value.code == 3
    message = capsys.readouterr().err
    assert PAYLOAD in message and SCRIPT in message


@pytest.mark.parametrize("changed,verdict,refused", [
    ("src/tools/build.py", "failed", False), ("src/tools/build.py", "unproven", False),
    ("src/tools/build.py", "proven", False), ("docs/readme", "failed", False),
    ("tools/release/payload.sh", "broken", False),
])
def test_join_refuses_only_missing_inputs_not_verdicts(request_inputs, monkeypatch, changed, verdict, refused):
    ports, team, _, base = request_inputs
    fake_tree(ports.files, team.repo, FILES)
    ports.files.remove(team.repo / "elsewhere/Makefile")
    monkeypatch.setattr(checks, "own_diff_paths", lambda *args: [changed])
    rec = dict(tree=str(team.repo), wo="w", base=base)
    if refused:
        with pytest.raises(SystemExit) as exc:
            checks.require_check_inputs(ports, team, rec, {PAYLOAD: verdict})
        assert exc.value.code == 3
    else:
        checks.require_check_inputs(ports, team, rec, {PAYLOAD: verdict})


def test_join_cannot_mistake_unreadable_inventory_for_no_checks(request_inputs, monkeypatch, capsys):
    ports, team, _, base = request_inputs
    fake_tree(ports.files, team.repo, FILES)
    ports.find_tool = lambda name: (None, ())
    monkeypatch.setattr(checks, "own_diff_paths", lambda *args: ["src/tools/build.py"])
    with pytest.raises(SystemExit) as refused:
        checks.require_check_inputs(ports, team, dict(tree=str(team.repo), wo="w", base=base), {})
    assert refused.value.code == 3 and "cannot read ccjin checks" in capsys.readouterr().err


def test_checkout_recovers_omitted_nested_declaration(request_inputs, monkeypatch):
    from dan.landing.checks import inputs

    ports, team, _, _ = request_inputs
    source = '[[check]]\nid="nested"\ncovers=["src"]\nrun=["make", "test"]'
    ports.files.write_text(team.repo / "jin.toml", "")
    ports.find_tool = lambda name: (None, ())

    def read_blob(deps, folder, verb, revision):
        assert (folder, verb, revision) == (team.repo, "show", "HEAD:tools/release/jin.toml")
        return source

    monkeypatch.setattr(inputs, "git_stdout", read_blob)
    (key, _, selected), = covering_checks(ports, team.repo, ["src/main"], {"tools/release/jin.toml"})
    assert key == "nested" and selected == ["src", "tools/release", "tools/release/jin.toml"]


def test_join_leaves_another_zones_covering_check_to_the_landing_run(request_inputs, monkeypatch):
    ports, team, _, base = request_inputs
    fake_tree(ports.files, team.repo, FILES)
    monkeypatch.setattr(checks, "own_diff_paths", lambda *args: ["src/tools/build.py"])
    monkeypatch.setattr(checks, "_own_check_ids", lambda *args: {"some-other-check"})
    rec = dict(tree=str(team.repo), wo="w", base=base, zone="lib")
    checks.require_check_inputs(ports, team, rec, {PAYLOAD: "unproven"})
