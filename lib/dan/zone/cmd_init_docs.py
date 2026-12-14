"""zone-tool init-docs: create missing zone docs with interface promises in the SPEC."""
from pathlib import Path


def cmd_init_docs(args: list[str], *, ports) -> int:
    zone = Path(args[0]) if args else Path(".")
    docs = zone / "docs"
    ports.files.ensure_folder(docs)
    sources = {"SPEC.md": ports.root / "lib/dan/zone/skeleton/zone-spec.md"}
    for name in ("TESTING.md", "APPLIED_ADRS.md", "CHANGELOG.md"):
        sources[name] = ports.root / "zone/docs" / name
    for name, source in sources.items():
        target = docs / name
        if ports.files.exists(target):
            print(f"keep   {target}")
        else:
            ports.files.write_atomic(target, ports.files.read_bytes(source), mode=ports.files.info(source).mode & 0o777)
            print(f"create {target}")
    return 0
