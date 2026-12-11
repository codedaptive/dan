"""zone-tool init-docs: copy the zone doc skeletons a zone's docs folder lacks."""
import shutil
from pathlib import Path

DOCS = ["SPEC.md", "INTERFACE.md", "TESTING.md", "APPLIED_ADRS.md", "CHANGELOG.md"]
SKELETON = Path(__file__).resolve().parents[2] / "zone" / "docs"


def cmd_init_docs(args):
    zone = Path(args[0]) if args else Path(".")
    docs = zone / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    for name in DOCS:
        target = docs / name
        if target.exists():
            print(f"keep   {target}")
        else:
            shutil.copy(SKELETON / name, target)
            print(f"create {target}")
    return 0
