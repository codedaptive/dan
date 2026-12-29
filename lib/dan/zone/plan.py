"""The runs and skipped paths test-one plans for one path."""
import os
from pathlib import Path

from dan.zone._pytest_name import _is_py_test
from dan.zone._runs_under_pytest import _runs_under_pytest
from dan.zone.is_helper_module import is_helper_module
from dan.zone.cargo_folder_targets import cargo_folder_targets
from dan.zone.cargo_test_file_command import cargo_test_file_command
from dan.zone.check_outside_kind import check_outside_kind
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
    name = path.name
    if name.endswith(".sh"):
        return "sh"
    if name.endswith(".py") and not _is_py_test(name) and name not in REPO_TEST_NOT_SCRIPTS:
        if _runs_under_pytest(path, ports=ports):
            return "py"
        return "helper" if is_helper_module(path, ports=ports) else "script"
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
        crate = Path(norm).parent.parent
        if test.parent.name != "tests" or crate == Path("."):
            continue
        if not is_file(rust_root / crate / "Cargo.toml", ports=ports):
            continue
        if _rust_test(test, norm, rust_root, group, ports=ports):
            yield "cargo", norm


def _rust_test(path, norm, rust_root, group, *, ports):
    if rust_root is None or group != "unit" or path.suffix != ".rs":
        return False
    return cargo_test_file_command(rust_root, Path(norm), ports=ports) is not None


def _nested_cargo_runs(path, norm, rust_root, group, *, ports):
    if rust_root is None or group != "integration":
        return []
    folder = Path(norm)
    if path.suffix == ".rs" and is_file(path, ports=ports):
        folder = next((parent for parent in folder.parents if parent.parent.name == "tests"), None)
    if folder is None:
        return []
    return [("cargo", (folder / target.name).as_posix())
            for target in cargo_folder_targets(rust_root, rust_root / folder, ports=ports)]


def plan_tests(path, rel, owned, group="unit", kinds=False, *, rust_root: Path | None = None, ports):
    runs, skipped, shells = [], [], []
    norm = os.path.normpath(rel)

    def script(rel_file, kind, folder_group, gate):
        if kind == "helper":
            skipped.append((rel_file, "helper"))
        elif gate and folder_group != group:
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
        elif (path.suffix == ".py" and (py_kind := _repo_script_kind(path, ports=ports))
              and (not owned or py_kind == "helper")):
            script(rel, py_kind, folder_group, gate=False)
        elif path.suffix == ".py" and (not owned or _is_py_test(path.name)):
            runs.append(("py", rel))
        elif path.suffix == ".sh" and (not owned or path.parent.name == "tests"):
            shells.append((rel, path))
        elif _rust_test(path, norm, rust_root, group, ports=ports):
            runs.append(("cargo", rel))
    runs.extend(_nested_cargo_runs(path, norm, rust_root, group, ports=ports))
    if owned and ("py", rel) in runs:
        outside = check_outside_kind(path, rel, norm, group, _py_tests, ports=ports)
        if outside is not None:
            runs.remove(("py", rel))
            skipped += outside
    for sh, sh_path in shells:
        if Path(sh).name == "run.sh":
            skipped.append((sh, "run.sh"))
        elif kinds and sh_path and (sh_kind := ports.rules.shell_skip_kind(sh_path, sh, group, files=ports.files)):
            skipped.append((sh, sh_kind))
        else:
            runs.append(("sh", sh))
    return runs, skipped
