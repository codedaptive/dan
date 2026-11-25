#!/opt/homebrew/bin/python3 -u
"""codeteam-slot waits for the same build already running in the same tree instead of starting it twice (2026-11-08).
A second build through bin/cargo with unchanged sources and RUSTC_WRAPPER empty rebuilds nothing (the sccache-wt path
is not covered here)."""
import json, os, re, runpy, subprocess, sys, tempfile
from pathlib import Path
setup = runpy.run_path(str(Path(__file__).resolve().parents[1] / "buildq-pysetup.py"))
slot = setup["load"]("codeteam-slot", "slot")
q = Path(tempfile.mkdtemp(prefix="slot-same-")); fails = 0; skipped = None
def t(label, cond):
    global fails; print(("  PASS " if cond else "  FAIL ") + label); fails += not cond
wt = slot.build_worktree()
other = subprocess.Popen(["sleep", "30"])
(q / "a.json").write_text(json.dumps({"ticket": "a", "kind": "slot", "state": "running", "worktree": wt,
                                      "command": ["cargo", "check"], "pid": other.pid}))
t("the same command in the same tree, still running, is found", (slot.same_build_running(q, "cargo", ["check"]) or {}).get("ticket") == "a")
t("another command is not", slot.same_build_running(q, "cargo", ["test"]) is None)
other.kill(); other.wait()
t("a job whose process is gone is not", slot.same_build_running(q, "cargo", ["check"]) is None)

try:
    slot.real_tool("cargo")
except SystemExit:
    skipped = "the same-sources rebuild guard (no real cargo on PATH or ~/.cargo/bin)"
    print(f"  SKIP {skipped}")
else:
    with tempfile.TemporaryDirectory(prefix="slot-same-") as tmp:
        root = setup["cargo_workspace"](Path(tmp))
        env = dict(os.environ, CARGO_TERM_VERBOSE="true", CARGO_TERM_COLOR="never", RUSTC_WRAPPER="",
                   CODETEAM_SLOT_HELD="1", CARGO_TARGET_DIR=str(root / "target"), CARGO_NET_OFFLINE="true")
        cmd = [str(Path(__file__).resolve().parents[3] / "bin" / "cargo"), "build", "--workspace"]
        first = subprocess.run(cmd, cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        second = subprocess.run(cmd, cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        rustc_lines = re.findall(r"^\s*Running\b.*\brustc\b.*$", first.stdout, re.MULTILINE)
        for label, ok, output in (
            ("first cargo build succeeds", first.returncode == 0, first.stdout),
            ("first cargo build runs rustc without sccache", bool(rustc_lines) and
             all("sccache" not in line.lower() for line in rustc_lines), first.stdout),
            ("second cargo build succeeds", second.returncode == 0, second.stdout),
            ("second cargo build compiles nothing", not re.search(r"^\s*Compiling\s", second.stdout, re.MULTILINE), second.stdout),
            ("second cargo build has no dirty units", not re.search(r"^\s*Dirty\s", second.stdout, re.MULTILINE), second.stdout),
            ("second cargo build reports both units fresh", "Fresh base v" in second.stdout and
             "Fresh app v" in second.stdout, second.stdout),
        ):
            t(label, ok)
            if not ok:
                print("\n".join(output.splitlines()[-20:]))
print(f"{fails} failed" if fails else f"passed; skipped: {skipped}" if skipped else "all passed"); sys.exit(1 if fails else 0)
