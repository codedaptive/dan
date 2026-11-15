#!/opt/homebrew/bin/python3 -u
"""Stage 2's test roots below a plain owned folder (production D460, Q-tooling-roots (c), creator for Bob #4276):
a whole-repo lane path or a folder already a root adds no root inside it. The case builds its tree of folders and
package files in a temp folder, so the group is integration (S-27; rule 11)."""
import importlib.machinery
import importlib.util
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

# Restart markers and stage admissions live beside the queue; keep them out of the checkout.
os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")

HOME = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("cl_test_roots", str(HOME / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
loader.exec_module(cl)

# These fixtures represent teams that have already moved over.
cl.v54_unmoved = Mock(return_value=False)


def tooling_tree(tmp: str) -> tuple[Path, SimpleNamespace]:
    """moot's tooling lane: path ".", owning plain folders that hold independent packages, and a top-level file."""
    tree = Path(tmp)
    for folder in ("tools/packager/Sources", "tools/guardian/tests", "scripts/repo_sync/tests", "scripts/bin"):
        (tree / folder).mkdir(parents=True)
    (tree / "tools" / "packager" / "Package.swift").write_text("")
    team = SimpleNamespace(m={"lanes": [{"name": "tooling", "path": ".", "owns": ["tools", "scripts", "Makefile"]}]},
                           zones={"tooling": ["tools", "scripts", "Makefile"]},
                           c=lambda key, default: ["tools/guardian"] if key == "skip_tests" else default)
    return tree, team


def test_a_whole_repo_path_or_a_folder_already_a_root_adds_nothing() -> None:
    with tempfile.TemporaryDirectory(prefix="land-roots-") as tmp:
        tree, team = tooling_tree(tmp)
        assert cl.changed_roots(tree, ".", ["tools/packager/Package.swift"]) == []
        assert cl.changed_roots(tree, "tools/*", ["tools/packager/Package.swift"]) == []
        (tree / "tools" / "packager" / "Plugins" / "gen").mkdir(parents=True)
        (tree / "tools" / "packager" / "Plugins" / "gen" / "Package.swift").write_text("")
        team.zones["tooling"] = ["tools/packager"]       # a root already: it runs whole, a root inside it is not added
        assert cl.test_folders(team, tree, "tooling", "integration", ["tools/packager/Plugins/gen/x.swift"]) == [
            "tools/packager"]


if __name__ == "__main__":
    failed = 0
    for test in [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]:
        if len(sys.argv) > 1 and test.__name__ not in sys.argv[1:]:
            continue
        try:
            test()
            print(f"  PASS {test.__name__}")
        except Exception as exc:
            print(f"  FAIL {test.__name__}: {type(exc).__name__}: {exc}")
            failed += 1
    print(f"{failed} failed" if failed else "all passed")
    sys.exit(1 if failed else 0)
