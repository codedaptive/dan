#!/opt/homebrew/bin/python3 -u
"""The build queue holds a job back for sharing a worktree only when it builds there (2026-11-10): a Swift package or a
Rust crate; Python, shell and TypeScript test folders run side by side."""
import importlib.machinery
import importlib.util
import sys
import tempfile
from pathlib import Path

HOME = Path(__file__).resolve().parents[1]
ld = importlib.machinery.SourceFileLoader("bq", str(HOME / "bin" / "codeteam-buildq"))
sp = importlib.util.spec_from_loader("bq", ld)
bq = importlib.util.module_from_spec(sp)
sys.modules["bq"] = bq
ld.exec_module(bq)
W = Path(tempfile.mkdtemp(prefix="flow-two-"))
for d, f in {"kits/K": "Package.swift", "kits/K/rust": "Cargo.toml", "crates/c": "Cargo.toml", "crates/c/tests/sync": None,
             "v2": None, "zone/tests": None}.items():
    (W / d).mkdir(parents=True, exist_ok=True)
    if f:
        (W / d / f).write_text("")
fails = 0


def t(label, got, want):
    global fails
    ok = got == want
    print(("  PASS " if ok else "  FAIL ") + label + ("" if ok else f"  [{got!r}, wanted {want!r}]"))
    fails += not ok


port = lambda d, wt=str(W): bq.job_port({"key": f"one {d} owns=", "worktree": wt})
t("a Swift package is the swift port", port("kits/K"), "swift")
t("its Rust port is the rust port", port("kits/K/rust"), "rust")
t("a crate is the rust port", port("crates/c"), "rust")
t("a folder inside a crate is the rust port", port("crates/c/tests/sync"), "rust")
t("a Python folder shares no build: not held back", port("v2"), None)
t("nor a shell test folder", port("zone/tests"), None)
t("a folder that is not there keeps the old answer", port("gone"), "swift")
t("a job that is not a zone test is never held back", bq.job_port({"key": "lane testing", "worktree": str(W)}), None)
print("all passed" if not fails else f"{fails} failed")
sys.exit(1 if fails else 0)
