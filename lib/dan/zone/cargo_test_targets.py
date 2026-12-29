"""The names of a Cargo package's test targets whose source lies under a folder."""
from collections.abc import Iterator
from pathlib import Path

from dan.zone.storage import is_file, matches


def _declared_targets(package: Path, entries: object, *, ports) -> Iterator[tuple[str, Path]]:
    for entry in entries if isinstance(entries, list) else ():
        if not isinstance(entry, dict) or not isinstance(name := entry.get("name"), str):
            continue
        paths = (entry["path"],) if "path" in entry else (f"tests/{name}.rs", f"tests/{name}/main.rs")
        for path in paths:
            if isinstance(path, str) and is_file(package / path, ports=ports):
                yield name, ports.files.resolve(package / path)
                break


def _auto_targets(package: Path, *, ports) -> Iterator[tuple[str, Path]]:
    for pattern in ("tests/*.rs", "tests/*/main.rs"):
        for source in matches(package, pattern, ports=ports):
            if is_file(source, ports=ports):
                name = source.stem if source.parent == package / "tests" else source.parent.name
                yield name, ports.files.resolve(source)


def cargo_test_targets(package: Path, folder: Path, manifest: dict, *, ports) -> tuple[str, ...]:
    targets = list(_declared_targets(package, manifest.get("test"), ports=ports))
    if manifest["package"].get("autotests") is not False:
        names, sources = {name for name, _ in targets}, {source for _, source in targets}
        targets += [(name, source) for name, source in _auto_targets(package, ports=ports)
                    if name not in names and source not in sources]
    return tuple(sorted({name for name, source in targets if source.is_relative_to(folder)}))
