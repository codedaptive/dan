"""Landing membership, missing symbols, covers and deferred moves."""

import pytest
from dan.fakes.index_backup import MemoryBackup
from dan.fakes.team import RequestTeam
from dan.landing.checks.covers import in_cover
from dan.landing.landing.attribution import function_ranges, missing_name, squash_hunks
from dan.landing.landing.membership import landing_members
from dan.landing.moves.publish import folderless_failures
from dan.testing.landing_folders import folder_case


@pytest.mark.parametrize(
    "record, expected",
    [
        pytest.param({"change_id": "A", "zone": "app"}, [{"change_id": "A", "zone": "app"}], id="single"),
        pytest.param(
            {"batch": [{"change_id": "A"}, {"change_id": "B"}]},
            [{"change_id": "A"}, {"change_id": "B"}],
            id="batch-order",
        ),
    ],
)
def test_landing_members(record, expected):
    assert landing_members(record) == expected


@pytest.mark.parametrize(
    "failure, expected",
    [
        (
            "crates/cli/src/check/settle_rule.rs:46 error[E0425]: cannot find function `run_clippy_with_config_files_as` in crate `engines`",
            "run_clippy_with_config_files_as",
        ),
        (
            "error[E0425]: cannot find function run_clippy_with_config_files_as in crate engines",
            "run_clippy_with_config_files_as",
        ),
        ("error[E0433]: failed to resolve: use of undeclared type `Engine`", "Engine"),
        ("src/lib.rs:7 error[E0412]: cannot find type `Engine` in this scope", "Engine"),
        ("error[E0599]: no method named `drive` found for struct `Engine`", "drive"),
        ("error[E0599]: no function or associated item named `new` found for struct `Engine`", "new"),
        (
            "error[E0599]: no variant or associated item named `Bogus` found for enum `Mode` in the current scope",
            "Bogus",
        ),
        ("error[E0599]: no associated item named `MAX` found for type `u8`", "MAX"),
        ("app/main.py:2 ImportError: cannot import name 'Engine' from 'engines'", "Engine"),
        ("ImportError: cannot import name Engine from engines", "Engine"),
        ("app/main.py:4 AttributeError: module 'engines' has no attribute 'drive'", "drive"),
        ("AttributeError: module engines has no attribute drive", "drive"),
        ("tests/test_app.py:8 AssertionError: expected Engine", None),
        ("src/lib.rs:3 error[E0308]: mismatched types", None),
        ("tests/test_app.py:8 test failed", None),
    ],
    ids=[
        "rust-function-quoted",
        "rust-function-bare",
        "rust-resolution",
        "rust-type",
        "rust-method",
        "rust-associated",
        "rust-variant-associated",
        "rust-associated-item",
        "python-import-quoted",
        "python-import-bare",
        "python-attribute-quoted",
        "python-attribute-bare",
        "assertion",
        "rust-types",
        "test-failure",
    ],
)
def test_missing_name(failure, expected):
    assert missing_name(failure) == expected


@pytest.mark.parametrize(
    "zones, folders, previous, expected",
    [
        pytest.param(["gone"], set(), {"gone": "failed: boom"}, {"gone": "failed: boom"}, id="failed"),
        pytest.param(["gone"], set(), {"gone": "published: requests"}, {"gone": "published: requests"}, id="published"),
        pytest.param(
            ["gone"],
            set(),
            {"gone": "failed-after-publish"},
            {"gone": "failed-after-publish"},
            id="failed-after-publish",
        ),
        pytest.param(["gone"], set(), {"gone": "conflicted"}, {"gone": "conflicted"}, id="conflicted"),
        pytest.param(
            ["gone"],
            set(),
            {"gone": "refused@0123456789ab: no squash-of"},
            {"gone": "refused@0123456789ab: no squash-of"},
            id="refused",
        ),
        pytest.param(
            ["gone"],
            set(),
            {"gone": "published: refused@0123456789ab: no squash-of"},
            {"gone": "published: refused@0123456789ab: no squash-of"},
            id="published-refused",
        ),
        pytest.param(["gone"], set(), {"gone": "later"}, {}, id="put-off"),
        pytest.param(["here"], {"here"}, {"here": "failed: boom"}, {}, id="has-folder"),
        pytest.param(
            ["gone"],
            set(),
            {"gone": "failed: boom", "other": "failed: x"},
            {"gone": "failed: boom"},
            id="outside-zones",
        ),
        pytest.param(["gone"], {"other"}, {"gone": 3}, {}, id="non-string"),
    ],
)
def test_folderless_failures(zones, folders, previous, expected):
    assert folderless_failures(zones, folders, previous) == expected


def test_snapshot_excludes_unlisted_folder():
    assert folderless_failures(["here"], set(), {"here": "failed: boom"}) == {"here": "failed: boom"}


@pytest.mark.parametrize(
    "covers, paths, expected",
    [
        pytest.param([], [], True, id="whole-repository"),
        pytest.param(["src"], ["src/deep/d.py"], True, id="directory-prefix"),
        pytest.param(["src/"], ["src/deep/d.py"], True, id="trailing-slash"),
        pytest.param(["*.py"], ["top.py"], True, id="top-level-glob"),
        pytest.param(["*.py"], ["src/a.py"], False, id="glob-does-not-cross-slash"),
        pytest.param(["src/*.py"], ["src/a.py"], True, id="component-glob"),
        pytest.param(["src/a.py/deep"], ["src/a.py"], False, id="cover-longer-than-path"),
        pytest.param(["Src"], ["src/a.py"], False, id="case-sensitive"),
        pytest.param(["lib", "src"], ["doc/a", "src/deleted.py"], True, id="any-cover-any-path"),
        pytest.param(["src"], ["src2/a.py"], False, id="component-boundary"),
    ],
)
def test_in_cover(covers, paths, expected):
    assert in_cover(covers, paths) is expected


@pytest.mark.parametrize(
    ("rows", "line", "expected"),
    [
        pytest.param([("function", "run", 2, 7)], 1, [], id="before"),
        pytest.param([("function", "run", 2, 7)], 2, [("run", 2, 7)], id="first"),
        pytest.param([("function", "run", 2, 7)], 7, [("run", 2, 7)], id="last"),
        pytest.param([("function", "run", 2, 7)], 8, [], id="after"),
        pytest.param([("function", "outer", 1, 10), ("function", "inner", 3, 4)], 8, [("outer", 1, 10)], id="outer"),
        pytest.param(
            [("function", "outer", 3, 10), ("function", "inner", 3, 4)], 3, [("inner", 3, 4)], id="same-start"
        ),
        pytest.param(
            [("function", "inner", 3, 4), ("function", "outer", 1, 10)], 3, [("inner", 3, 4)], id="reverse-inner"
        ),
        pytest.param(
            [("function", "inner", 3, 4), ("function", "outer", 1, 10)], 8, [("outer", 1, 10)], id="reverse-outer"
        ),
        pytest.param(
            [("function", "inner", 3, 4), ("function", "outer", 3, 10)], 3, [("inner", 3, 4)], id="reverse-same-start"
        ),
        pytest.param([("file", "a.py", 1, 20), ("function", "run", 5, 8)], 3, [], id="module-level"),
        *[
            pytest.param([(kind, "symbol", 1, 10)], 3, [], id=kind)
            for kind in ("class", "variable", "file", "import", "constant")
        ],
        pytest.param([("method", "run", 2, 7)], 3, [("run", 2, 7)], id="method"),
    ],
)
def test_innermost_symbol(rows, line, expected):
    ports = folder_case()
    team = RequestTeam(ports)
    db = team.repo / ".codegraph" / "codegraph.db"
    ports.files.ensure_folder(db.parent)
    ports.files.write_text(db, "")
    ports.backup = MemoryBackup(ports.files, {db: {"a.py": rows}})
    assert function_ranges(ports, team, team.repo, "a.py", line) == expected
    assert function_ranges(ports, team, team.repo, "absent", line) is None


def test_new_side_hunks_include_deletions(landing_case):
    ports, team = landing_case
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    files = git.working(repo).files
    files["app/a.py"] = b"1\n2\n3\n4\n5\n6\n7\nold\n"
    files["lib/b.py"] = b"1\n2\n3\ngone\ngone too\n"
    files[".jin/status"] = files["validation/jin/run.json"] = b"gone too\n"
    git.stage(repo)
    git.commit(repo, "base")
    files["app/a.py"] = b"1\n2\none\ntwo\n3\n4\n5\n6\n7\nnew\n"
    files["lib/b.py"] = b"1\n2\n3\n"
    del files[".jin/status"], files["validation/jin/run.json"]
    git.stage(repo)
    tip = git.commit(repo, "squash")
    assert squash_hunks(ports, team, tip) == {"app/a.py": [(3, 4), (10, 10)], "lib/b.py": [(3, 3)]}
