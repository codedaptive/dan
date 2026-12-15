from types import SimpleNamespace

from dan.fakes.proc import FakeProc
from dan.integration.loose_owned import loose_owned_tests
from dan.integration.program_modules import program_modules
from dan.integration.reach import reaching_tests
from dan.integration.refresh_lanes import refresh_lanes
from dan.integration.rit_roots import rit_roots
from dan.integration.rit_steps import rit_steps
from dan.model.process import Result


def test_reach_follows_helper(shared_files, tmp_path):
    tracked = {"one.py": "from helper import value", "two.py": "import elsewhere",
               "helper.py": "import changed", "changed.py": "", "elsewhere.py": ""}
    shared_files.ensure_folder(tmp_path / "tests")
    for name, text in tracked.items():
        where = "tests/" if name in ("one.py", "two.py") else ""
        shared_files.write_text(tmp_path / where / name, text)
    proc = FakeProc(shared_files.clock, files=shared_files)

    def list_files(call):
        assert call.cwd == str(tmp_path) and call.argv == ("git", "ls-files", "-z")
        paths = shared_files.walk_files(tmp_path)
        return 0, Result(0, b"\0".join(str(path.relative_to(tmp_path)).encode() for path in paths))

    proc.programs["git"] = list_files
    ports = SimpleNamespace(proc=proc, files=shared_files)
    assert reaching_tests(tmp_path, "tests", ["changed.py"], (".md",), ports=ports) == ["tests/one.py"]
    assert reaching_tests(tmp_path, "tests", ["unknown"], (".md",), ports=ports) is None


def test_selector_prunes_builds(shared_files, tmp_path):
    for name, text in [("tests/a", "inherit_case"), ("tests/.build/b", "rit_case"),
                       ("pkg/Tests/c", "fn rit_case"), ("src/d", "rit_case")]:
        path = tmp_path / name
        shared_files.ensure_folder(path.parent)
        shared_files.write_text(path, text)
    assert rit_roots(tmp_path, ["tests", "pkg/Tests", "src"], "rit_", files=shared_files) == ["pkg/Tests"]


def test_rit_uses_tool_lookup():
    result = rit_steps(SimpleNamespace(m={}), None, "lib", "rit_", [], lane_rec=lambda *_: {"jin_checks": {"integration": ["app"]}},
                       find_tool=lambda name: ("/tool dir/" + name, None), test_folders=None, rit_roots=None,
                       test_template="")
    assert result == [("rits lib (ccjin)", "'/tool dir/ccjin' run app")]


def test_rit_prove_uses_only_tool_lookup():
    team = SimpleNamespace(m={"land": {"jin": 2}})
    steps = rit_steps(team, None, "lib", "rit_", [], lane_rec=None, test_folders=None, rit_roots=None,
                      find_tool=lambda name: ("/tool dir/" + name, None), test_template="")
    assert steps == [("rits lib (cjin)", "'/tool dir/cjin' prove --json")]


def test_owned_outside_roots(shared_files, tmp_path):
    shared_files.ensure_folder(tmp_path / "tests")
    for rel in ("tests/unit.py", "loose.py", "helper.py"):
        shared_files.touch(tmp_path / rel)
    files = loose_owned_tests(tmp_path, ["*.py", "tests/*.py", "loose.py"], ["tests"],
                              lambda path, rel: [rel] if rel != "helper.py" else [],
                              ports=SimpleNamespace(files=shared_files))
    assert files == ["loose.py"]


def test_refresh_only_changed_once(shared_files, tmp_path):
    selected = tmp_path / "sample.toml"
    proc = FakeProc(shared_files.clock, files=shared_files)
    calls = []

    def sync(call):
        calls.append(call.argv)
        return 0, Result(1, b"one\ntwo\nthree\nfour\n")

    proc.programs["codeteam"] = sync
    messages = refresh_lanes(tmp_path, ["sample.toml"], [selected, selected, tmp_path / "other"], "codeteam",
                             ports=SimpleNamespace(files=shared_files, proc=proc))
    assert calls == [("codeteam", "sync-lanes", str(selected))]
    assert len(messages) == 1 and messages[0].endswith("two\nthree\nfour")


def test_restart_inputs_for_older_checkout(shared_files, tmp_path):
    shared_files.ensure_folder(tmp_path / "share")
    shared_files.write_text(tmp_path / "land", "import codeteam_a")
    shared_files.write_text(tmp_path / "share/codeteam_a.py", "import codeteam_b")
    shared_files.write_text(tmp_path / "share/codeteam_b.py", "import codeteam_a")
    assert program_modules(tmp_path, "land", ports=SimpleNamespace(files=shared_files)) == {
        "land", "share/codeteam_a.py", "share/codeteam_b.py"}
