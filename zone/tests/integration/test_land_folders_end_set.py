# codechi:test zit
"""Manual set cleanup can race the last member's publication."""
import json
import subprocess
from types import SimpleNamespace

import pytest

from dan.adapters.files import LocalFiles
from dan.fakes.team import RequestTeam
from dan.model.errors import JjError, WujiRefused
from dan.model.release_result import ReleaseResult
from dan.landing.folders.set_command import cmd_set
from dan.landing.folders.sets import end_set
from dan.landing.land_files import SETS_FILE
from tests.unit.landing_cases import landing_case  # noqa: F401


@pytest.mark.parametrize("concurrent", [False, True])
def test_end_reports_each_release_and_is_repeatable(landing_case, concurrent, capsys):
    ports, team = landing_case
    path = team.dir / SETS_FILE
    members = [{"zone": "app", "wo": "w0"}, {"zone": "web", "wo": "w1"}]
    remaining = {"other": {"members": []}}
    team.save_record(path, {"pair": {"members": members}, **remaining})
    requests = [dict(wo=f"w{i}", zone="web" if i == 1 else "app", workspace=f"rwt-w{i}",
                     tree=f"/gone/{i}", held=i == 6) for i in range(7)]
    originals = []
    for rec in requests:
        partner = "app" if rec["zone"] == "web" else "web"
        original = dict(rec, partners=[partner], v55_set="pair", merge_parents=["base", partner])
        originals.append(original)
        team.save_wo(original)

    def report(line):
        print(line)
        if concurrent and line == "set pair: w1 taken out of the set":
            team.save_record(path, remaining)

    ports.emit = report
    args = SimpleNamespace(end=True, name="pair", members=[])
    cmd_set(ports, team, args)
    assert [team.wo(rec["wo"]) for rec in requests] == requests[:2] + originals[2:]
    assert json.loads(ports.files.read_text(path)) == remaining
    assert capsys.readouterr().out.splitlines() == [
        "set pair: w0 queried in 0.0s",
        "set pair: w1 queried in 0.0s",
        *(f"set pair: w{i} taken out of the set" for i in range(2)),
        "set pair: already ended" if concurrent else "set pair: ended",
    ]
    saved = ports.files.info(path)
    cmd_set(ports, team, args)
    assert ports.files.info(path) == saved
    assert capsys.readouterr().out == "set pair: already ended\n"


@pytest.mark.parametrize("partners", [["web"], []], ids=["partner-merge", "no-partner"])
def test_end_reports_removed_partner_merges(landing_case, tmp_path, capsys, partners):
    ports, _ = landing_case
    ports.files = LocalFiles()
    team = RequestTeam(ports, root=tmp_path)
    ports.history.codeteam_ccwuji = lambda *args, **kwargs: {"base": "base", "partners": []}
    tree = tmp_path / "A"
    tree.mkdir()
    subprocess.run(["git", "init", "-q", str(tree)], check=True, capture_output=True)
    team.save_record(team.dir / SETS_FILE, {"pair": {"members": [
        {"zone": "app", "wo": "A"}, {"zone": "web", "wo": "B"},
    ]}})
    team.save_wo({"wo": "A", "zone": "app", "workspace": "A", "tree": str(tree),
                  "partners": partners, "v55_set": "pair"})
    calls = []

    def release(folder):
        calls.append(folder)
        return ReleaseResult("released", "base", "f", "t")

    ports.history.release_folder = release

    cmd_set(ports, team, SimpleNamespace(end=True, name="pair", members=[]))

    output = capsys.readouterr().out.splitlines()
    matching = [i for i, line in enumerate(output) if str(tree) in line.split() and "web" in line.split()]
    assert calls == ([str(tree)] if partners else [])
    assert len(matching) == (1 if partners else 0)
    if partners:
        assert matching[0] < output.index("set pair: A taken out of the set")


@pytest.mark.parametrize("joined, exit_code, released, unrelated", [
    pytest.param("never", 3, False, False, id="unjoined-partner-holds-release"),
    pytest.param("joined", None, True, False, id="all-joined-releases"),
    pytest.param("landed", None, True, False, id="landed-partner-releases"),
    pytest.param("joined", None, True, True, id="unrelated-live-and-held-not-collected"),
])
def test_end_set_waits_for_unjoined_partner(landing_case, tmp_path, capsys, joined, exit_code, released, unrelated):
    ports, _ = landing_case
    ports.files = LocalFiles()
    team = RequestTeam(ports, root=tmp_path)
    ports.history.codeteam_ccwuji = lambda *args, **kwargs: {"base": "base", "partners": []}
    tree = tmp_path / "A"
    tree.mkdir()
    subprocess.run(["git", "init", "-q", str(tree)], check=True, capture_output=True)
    path = team.dir / SETS_FILE
    team.save_record(path, {"pair": {"members": [{"zone": "app", "wo": "A"}, {"zone": "web", "wo": "B"}]}})
    original_set = ports.files.read_text(path)
    original_a = {"wo": "A", "zone": "app", "workspace": "A", "tree": str(tree),
                  "partners": ["web/B"], "v55_set": "pair"}
    team.save_wo(original_a)
    partner = {"wo": "B", "zone": "web", "workspace": "B", "tree": str(tmp_path / "gone"),
               **({"joined": "2026-12-24T00:00:00Z"} if joined != "never" else {})}
    if joined == "landed":
        team.save_record(team.wo_file("B").with_suffix(".landed.json"), partner)
    else:
        team.save_wo(partner)
    if unrelated:
        x = {"wo": "X", "zone": "app", "workspace": "X", "tree": str(tmp_path / "X"),
             "partners": ["web/Y"], "v55_set": "pair"}
        h = {"wo": "H", "zone": "app", "workspace": "H", "tree": str(tmp_path / "H"),
             "partners": ["web/Y"], "held": {"because": "waits", "at": "2026-12-24T00:00:00Z"}}
        for record in (x, h):
            (tmp_path / record["wo"]).mkdir()
            subprocess.run(["git", "init", "-q", record["tree"]], check=True, capture_output=True)
            team.save_wo(record)
        team.save_wo({"wo": "Y", "zone": "web", "workspace": "Y", "tree": str(tmp_path / "missing")})
    calls = []

    def release(folder):
        calls.append(folder)
        return ReleaseResult("released", "base", "f", "t")

    ports.history.release_folder = release
    actual_exit = None
    try:
        cmd_set(ports, team, SimpleNamespace(end=True, name="pair", members=[]))
    except SystemExit as error:
        actual_exit = error.code
    captured = capsys.readouterr()
    output = captured.out.splitlines()
    if unrelated:
        assert team.wo("X") == x
        assert team.wo("H") == h
        assert all(not {"X", "X's", "H", "H's"} & set(line.split()) and "held," not in line
                   for line in (captured.out + captured.err).splitlines())
    assert actual_exit == exit_code
    assert calls == ([str(tree)] if released else [])
    if released:
        assert "pair" not in json.loads(ports.files.read_text(path))
        assert "set pair: A taken out of the set" in output
        assert "set pair: ended" in output
        assert not {"partners", "v55_set"} & team.wo("A").keys()
    else:
        assert ports.files.read_text(path) == original_set
        assert team.wo("A") == original_a
        assert sum(bool({"pair", "pair:"} & set(line.split())) and "web/B" in line.split() for line in output) == 1
        assert "set pair: ended" not in output


@pytest.mark.parametrize("fault", ["leftover", "refusal"])
def test_end_releases_leftover_or_preserves_retry(landing_case, tmp_path, capsys, fault):
    ports, _ = landing_case
    ports.files = LocalFiles()
    team = RequestTeam(ports, root=tmp_path)
    ports.history.JjError = JjError
    ports.history.codeteam_ccwuji = lambda *args, **kwargs: {"base": "base", "partners": []}
    members = [{"zone": "app", "wo": "A"}, {"zone": "web", "wo": "B"}]
    original = {"pair": {"named": "first", "members": members}}
    path = team.dir / SETS_FILE
    team.save_record(path, original)
    trees = [tmp_path / name for name in ("A", "B", "C")]
    for i, tree in enumerate(trees):
        tree.mkdir()
        if fault != "leftover" or i != 1:
            subprocess.run(["git", "init", "-q", str(tree)], check=True, capture_output=True)
        else:
            (tree / ".ccting").mkdir()
        team.save_wo({"wo": tree.name, "zone": "app" if i == 0 else "web", "workspace": tree.name,
                      "tree": str(tree), "partners": ["web" if i == 0 else "app"],
                      "v55_set": "pair", "merge_parents": ["base", "partner"]})
    unnamed = team.wo("C").copy()
    calls = []
    failing = [fault == "refusal"]

    def release(folder):
        calls.append(folder)
        if folder == str(trees[1]) and failing[0]:
            raise WujiRefused({"exit": 5, "outcome": "failed", "lines": []})
        return ReleaseResult("released", "base", "f", "t")

    ports.history.release_folder = release
    args = SimpleNamespace(end=True, name="pair", members=[])
    if fault == "leftover":
        cmd_set(ports, team, args)
        output = capsys.readouterr().out.splitlines()
        assert calls == [str(trees[0])]
        assert sum("B" in line.split() and str(trees[1]) in line.split() for line in output) == 1
        for tree in trees[:2]:
            assert not {"partners", "v55_set", "merge_parents"} & team.wo(tree.name).keys()
        assert team.wo("C") == unnamed
        assert all("C" not in line.split() for line in output)
        assert json.loads(ports.files.read_text(path)) == {}
        assert output[-1] == "set pair: ended"
        return

    error = None
    try:
        cmd_set(ports, team, args)
    except (SystemExit, JjError) as exc:
        error = exc
    assert isinstance(error, SystemExit)
    assert error.code == 5
    assert json.loads(ports.files.read_text(path)) == original
    held = [tree for tree in trees[:2] if "partners" in team.wo(tree.name)]
    released = [tree for tree in trees[:2] if tree not in held]
    assert team.wo("C") == unnamed
    assert str(trees[2]) not in calls
    assert trees[0] in released and trees[1] in held
    stderr = capsys.readouterr().err
    for tree in held:
        assert tree.name in stderr.split() and str(tree) in stderr.split()
    for tree in released:
        assert tree.name not in stderr.split() and str(tree) not in stderr.split()
    calls.clear()
    failing[0] = False
    cmd_set(ports, team, args)
    assert set(calls) == {str(tree) for tree in held}
    assert team.wo("C") == unnamed
    assert json.loads(ports.files.read_text(path)) == {}
    assert capsys.readouterr().out.splitlines()[-1] == "set pair: ended"


def test_end_without_set_file_does_not_create_one(landing_case, capsys):
    ports, team = landing_case
    args = SimpleNamespace(end=True, name="pair", members=[])
    cmd_set(ports, team, args)
    assert capsys.readouterr().out == "set pair: already ended\n"
    assert not ports.files.exists(team.dir / SETS_FILE)
    args.members = ["app:w"]
    with pytest.raises(SystemExit) as error:
        cmd_set(ports, team, args)
    assert error.value.code == 2


def test_end_keeps_replacement_with_same_name(landing_case, capsys):
    ports, team = landing_case
    path = team.dir / SETS_FILE
    old = {"named": "first", "members": [{"zone": "app", "wo": "W"}]}
    new = {"pair": dict(old, named="later")}
    team.save_record(path, new)
    end_set(ports, team, "pair", old)
    assert json.loads(ports.files.read_text(path)) == new
    assert "kept the new set" in capsys.readouterr().out
