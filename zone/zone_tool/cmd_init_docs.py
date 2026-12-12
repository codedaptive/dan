"""zone-tool init-docs: create missing zone docs with interface promises in the SPEC."""
import shutil
from pathlib import Path

_TOOL = Path(__file__).resolve().parent
_DOCS = _TOOL.parent / "docs"
_SOURCES = {
    "SPEC.md": _TOOL / "skeleton" / "zone-spec.md",
    "TESTING.md": _DOCS / "TESTING.md",
    "APPLIED_ADRS.md": _DOCS / "APPLIED_ADRS.md",
    "CHANGELOG.md": _DOCS / "CHANGELOG.md",
}


def cmd_init_docs(args: list[str]) -> int:
    zone = Path(args[0]) if args else Path(".")
    docs = zone / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    for name, source in _SOURCES.items():
        target = docs / name
        if target.exists():
            print(f"keep   {target}")
        else:
            shutil.copy(source, target)
            print(f"create {target}")
    return 0
