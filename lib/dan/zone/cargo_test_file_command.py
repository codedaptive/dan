import shlex
from functools import partial
from pathlib import Path

from dan.zone.cargo_module_target import cargo_module_target
from dan.zone.cargo_test_targets import cargo_test_targets
from dan.zone.package_of import package_of
from dan.zone.storage import is_file, walk


def _test_target(file: Path, crate: Path, landing: bool, *, ports) -> tuple[str, str] | None:
    under_tests = file.is_relative_to(crate / "tests") and file.suffix == ".rs"
    if not landing and not under_tests:
        return None
    targets = cargo_test_targets(crate, ports=ports)
    resolved = ports.files.resolve(file)
    for path, name in targets.items():
        if ports.files.resolve(crate / path) == resolved:
            return name, ""
    if not under_tests:
        return None
    if file.parent == crate / "tests":
        return file.stem, ""
    return cargo_module_target(crate, file.relative_to(crate), targets, ports=ports)


def _own_package(crate: Path, *, ports) -> str | None:
    packages = ports.rules.cargo_package_folders(
        crate, walk=partial(walk, ports=ports), is_file=partial(is_file, ports=ports), read=ports.files.read_text)
    for name, folders in (packages or {}).items():
        if name and "." in (folders if isinstance(folders, tuple) else (folders,)):
            return name
    return None


def _filter_args(selector: str | None, prefix: str) -> list[str]:
    selector = selector or ""
    try:
        words = shlex.split(selector)
    except ValueError:
        words = selector.split()
    if prefix:
        filtered = False
        for index, word in enumerate(words):
            if word.startswith("-") or (index and words[index - 1] == "--skip"):
                continue
            words[index] = prefix + word
            filtered = True
        if not filtered:
            words.insert(0, prefix)
    return ["--", *words] if len(words) > 1 else words


def cargo_test_file_command(root: Path, target: Path, *, selector: str | None = None, landing: bool = False,
                            ports) -> list[str] | None:
    base = ports.files.resolve(root)
    crate = package_of(root, target.parent.as_posix(), ports=ports) or (base if landing else None)
    if crate is None or not crate.is_relative_to(base):
        return None
    found = _test_target(ports.files.resolve(root / target.parent) / target.name, crate, landing, ports=ports)
    if found is None:
        return None
    package = _own_package(crate, ports=ports)
    if package is None:
        return None
    test, prefix = found
    return [str(ports.root / "bin/cargo"), "test",
            "--manifest-path", (crate.relative_to(base) / "Cargo.toml").as_posix(),
            "-p", package, "--test", test, *_filter_args(selector, prefix)]
