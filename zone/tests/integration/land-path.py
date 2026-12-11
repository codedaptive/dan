#!/opt/homebrew/bin/python3 -u
"""The landing tool constructs its PATH at import, isolated from this runner."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def imported_path(home, inherited):
    env = os.environ.copy()
    env["HOME"] = str(home)
    env["CODETEAM_QUEUE_DIR"] = str(home / "queue")
    if inherited is None:
        env.pop("PATH", None)
    else:
        env["PATH"] = inherited
    child = """
import importlib.machinery
import importlib.util
import os
import sys
from types import SimpleNamespace
from unittest.mock import patch

loader = importlib.machinery.SourceFileLoader("cl_path", sys.argv[1])
spec = importlib.util.spec_from_loader(loader.name, loader)
module = importlib.util.module_from_spec(spec)
with patch("subprocess.run", return_value=SimpleNamespace(stdout="", stderr="", returncode=0)):
    loader.exec_module(module)
print(os.environ["PATH"])
"""
    result = subprocess.run(["/opt/homebrew/bin/python3", "-c", child, str(ROOT / "bin" / "codeteam-land")],
                            env=env, capture_output=True, text=True, check=True)
    return result.stdout.strip().split(":")


def test_import_path():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        prefix = [str(ROOT / "bin"), str(ROOT / "v2" / "bin"), str(home / ".cargo" / "bin"), "/opt/homebrew/bin",
                  str(home / ".local" / "bin")]
        cases = [("inherited_order", "/x/bin:/usr/bin", ["/x/bin", "/usr/bin", "/bin"]),
                 ("deduplicated", f"/opt/homebrew/bin:{ROOT / 'bin'}:/y", ["/y", "/usr/bin", "/bin"]),
                 ("unset", None, ["/usr/bin", "/bin"])]
        failed = []
        for name, inherited, suffix in cases:
            try:
                got = imported_path(home, inherited)
                assert got == prefix + suffix, f"got {got!r}, expected {prefix + suffix!r}"
            except (Exception, SystemExit) as exc:
                failed.append(name)
                print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
            else:
                print(f"  PASS {name}")
        assert not failed, f"failed rows: {', '.join(failed)}"


failed = 0
for test in [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)
             and (len(sys.argv) == 1 or k in sys.argv[1:])]:
    try:
        test()
        print(f"  PASS {test.__name__}")
    except (Exception, SystemExit) as exc:
        failed += 1
        print(f"  FAIL {test.__name__}: {type(exc).__name__}: {exc}")
print(f"{failed} failed" if failed else "all passed")
sys.exit(1 if failed else 0)
