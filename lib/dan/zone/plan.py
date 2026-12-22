"""The runs and skipped paths test-one plans for one path."""
import os
from pathlib import Path

from dan.zone._pytest_name import _is_py_test
from dan.zone._runs_under_pytest import _runs_under_pytest
from dan.zone.cargo_test_file_command import cargo_test_file_command
from dan.zone.storage import children, is_dir, is_file, matches, walk

TEST_ONE_SKIP_DIRS = {"__pycache__", "node_modules", "cargo-target", ".build"}
REPO_TEST_FOLDERS = {"tests/unit": "unit", "tests/integration": "integration", "tests/validation": "validation"}
REPO_TEST_NOT_SCRIPTS = ("conftest.py", "__init__.py")
KIND_FOLDERS = ("unit", "integration", "validation")


def _kind_folder_group(norm_dir):
    """The group whose scripts a folder (repo-relative, normalized) holds: a repo test folder's (REPO_TEST_FOLDERS), or
    <kind> for a folder <...>/tests/<kind> (KIND_FOLDERS); None for any other folder."""
    if norm_dir in REPO_TEST_FOLDERS:
        return REPO_TEST_FOLDERS[norm_dir]
    parent, kind = os.path.split(norm_dir)
    return kind if kind in KIND_FOLDERS and os.path.basename(parent) == "tests" else None


def _repo_script_kind(path, *, ports):
    """How a file directly inside a repo test folder runs: "sh" (bash), "py" (pytest, for a script with test functions
    that is not a program of its own: _runs_under_pytest), "script" (python3 FILE), or None (a pytest file by name,
    which pytest runs, or conftest.py, __init__.py and other files, which do not run)."""
    name = path.name
    if name.endswith(".sh"):
        return "sh"
    if name.endswith(".py") and not _is_py_test(name) and name not in REPO_TEST_NOT_SCRIPTS:
        return "py" if _runs_under_pytest(path, ports=ports) else "script"
    return None


def _test_files(folder, rel, accepts, skip, *, ports):
    for here, dirs, files in walk(folder, ports=ports):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in skip)
        yield from (Path(rel) / Path(here).relative_to(folder) / f for f in sorted(files) if accepts(f))


def _py_tests(folder, rel, *, ports):
    return map(str, _test_files(folder, rel, _is_py_test, TEST_ONE_SKIP_DIRS, ports=ports))


def _cargo_runs(folder, rel, rust_root, group, *, ports):
    if rust_root is None or group != "unit":
        return
    files = _test_files(folder, rel, lambda f: f.endswith(".rs"), TEST_ONE_SKIP_DIRS | {"target"}, ports=ports)
    for test in sorted(files, key=str):
        norm = os.path.normpath(test)
        if _rust_test(test, norm, rust_root, group, ports=ports):
            yield "cargo", norm


def _other_kind(path, norm, group, *, ports):
    """The kind a path names (folder_kind; for a folder, its own kind) when it is a kind other than group; else None."""
    kind = ports.rules.folder_kind(f"{norm}/x" if is_dir(path, ports=ports) else norm)
    return None if kind in (None, group) else kind


def _rust_test(path, norm, rust_root, group, *, ports):
    if rust_root is None or group != "unit" or path.suffix != ".rs":
        return False
    return cargo_test_file_command(rust_root, Path(norm), ports=ports) is not None


def plan_tests(path, rel, owned, group="unit", kinds=False, *, rust_root: Path | None = None, ports):
    """The runs for one path as [(kind, rel)], kind "py" (pytest), "script" (python3 FILE), "sh" (bash) or
    "cargo" (a .rs test file or a folder's crates' tests/<stem>.rs files, in the unit group with rust_root set
    to the repo root), plus the skipped paths as [(rel, why)], why "run.sh" or the group a skipped test file belongs to.
    kinds (CODETEAM_KINDS_BY_NAME=1): every other shell test, found in a tests folder, owned or given as DIR, runs
    only when its shell_test_kind is this group or None (a script that reads the group itself); one of another
    kind is skipped with that kind. A script directly inside a repo test folder keeps that folder's gate below.
    owned: the path came from CODETEAM_OWNS, where a FILE runs only if it is a test by name or path
    (a Python test file, a .sh in a folder named tests or a cargo test file) or a script in a repo test folder;
    given directly as DIR, any .py or .sh file runs. A repo test folder (REPO_TEST_FOLDERS), or a
    folder holding one, also runs each script directly inside it (the files Stage 2 runs), but only in that
    folder's group; an owned script outside its group is skipped too, while one given as DIR runs.
    An owned pytest file or folder whose kind (folder_kind; for a folder, its own kind) is a named kind other than
    group is not run, kinds by name or not: each of its pytest test files is skipped with that kind.
    The kind folders of the path's own tests folder (<path>/tests/unit, /integration, /validation;
    KIND_FOLDERS, D501), and the path itself when it is one, count as repo test folders of that kind.
    A file named run.sh is never run: by convention it is a manual runner for the folder's other
    tests (codeteam's tests/run.sh is slow and makes worktrees)."""
    runs, skipped, shells = [], [], []
    norm = os.path.normpath(rel)

    def script(rel_file, kind, folder_group, gate):
        if gate and folder_group != group:
            skipped.append((rel_file, folder_group))
        elif kind == "sh":
            shells.append((rel_file, None))
        else:
            runs.append((kind, rel_file))

    if is_dir(path, ports=ports):
        if any(_py_tests(path, rel, ports=ports)):
            runs.append(("py", rel))
        runs.extend(_cargo_runs(path, rel, rust_root, group, ports=ports))
        shdir = path if path.name == "tests" else path / "tests"
        if is_dir(shdir, ports=ports):
            for sh in sorted(matches(shdir, "*.sh", ports=ports)):
                if is_file(sh, ports=ports):
                    shells.append((str(Path(rel) / sh.relative_to(path)), sh))
        own_tests = norm if path.name == "tests" else os.path.join(norm, "tests")
        candidates = [*REPO_TEST_FOLDERS, *(os.path.join(own_tests, k) for k in KIND_FOLDERS), norm]
        for folder in dict.fromkeys(os.path.normpath(c) for c in candidates):
            folder_group = _kind_folder_group(folder)
            if not folder_group or (folder != norm and not folder.startswith(norm + "/")):
                continue
            inside = path / os.path.relpath(folder, norm)
            if not is_dir(inside, ports=ports):
                continue
            for f in sorted(children(inside, ports=ports)):
                kind = _repo_script_kind(f, ports=ports) if is_file(f, ports=ports) else None
                if kind:
                    script(str(Path(rel) / f.relative_to(path)), kind, folder_group, gate=True)
    elif is_file(path, ports=ports):
        folder_group = _kind_folder_group(os.path.dirname(norm))
        kind = _repo_script_kind(path, ports=ports) if folder_group else None
        if kind:
            script(rel, kind, folder_group, gate=owned)
        elif path.suffix == ".py" and (not owned or _is_py_test(path.name)):
            runs.append(("py", rel))
        elif path.suffix == ".sh" and (not owned or path.parent.name == "tests"):
            shells.append((rel, path))
        elif _rust_test(path, norm, rust_root, group, ports=ports):
            runs.append(("cargo", rel))
    if owned and ("py", rel) in runs and (other := _other_kind(path, norm, group, ports=ports)):
        runs.remove(("py", rel))
        skipped += [(t, other) for t in (_py_tests(path, rel, ports=ports) if is_dir(path, ports=ports) else [rel])]
    for sh, sh_path in shells:
        if Path(sh).name == "run.sh":
            skipped.append((sh, "run.sh"))
        elif kinds and sh_path and (sh_kind := ports.rules.shell_skip_kind(sh_path, sh, group, files=ports.files)):
            skipped.append((sh, sh_kind))
        else:
            runs.append(("sh", sh))
    return runs, skipped
