#!/bin/bash
# Check rule_text() with MOOT owns paths, pin the no-owns notice, and check a
# non-MOOT control. Each notice comes from an isolated Python import.
root="$(cd "$(dirname "$0")/../.." && pwd)"

notice() {
  /opt/homebrew/bin/python3 -I - "$root/share/claude-hooks" "$1" "$2" <<'PY'
import importlib.util
import os
import sys

for key in list(os.environ):
    if key.startswith(("CODETEAM_", "CT_")):
        del os.environ[key]
os.environ.update({
    "CODETEAM_ZONE": "packages/kits/AKit",
    "CODETEAM_SESSION": "AKit",
    "CODETEAM_SWT": f"/nonexistent/{sys.argv[2]}/workcrews/AKit/repo-AKit",
    "CODETEAM_HOME": "/nonexistent/home",
})
if sys.argv[3] == "owns":
    os.environ["CODETEAM_OWNS"] = "packages/libs/ALib:packages/libs/BLib"
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
spec = importlib.util.spec_from_file_location("zone_guard", os.path.join(sys.argv[1], "zone-guard.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
print(mod.rule_text())
PY
}

MOOT_OWNS="$(notice team-moot owns)"
MOOT_NO_OWNS="$(notice team-moot no-owns)"
NON_MOOT="$(notice team-x owns)"
PASS=0; FAIL=0
row() {
  if [ "$1" = 0 ]; then PASS=$((PASS+1)); echo "  PASS $2"; else FAIL=$((FAIL+1)); echo "  FAIL $2"; fi
}

if [[ "$MOOT_OWNS" == *'in zone `packages/kits/AKit`, `packages/libs/ALib`, `packages/libs/BLib`, and nowhere else.'* ]]; then r=0; else r=1; fi
row "$r" "MOOT owns: zone notice names all three paths"
if [[ "$MOOT_OWNS" == *'Edit only files under `packages/kits/AKit`, `packages/libs/ALib`, `packages/libs/BLib`, plus your zone'\''s own SPEC'* ]]; then r=0; else r=1; fi
row "$r" "MOOT owns: edit notice names all three paths and the docs exception"
if [[ "$MOOT_OWNS" == *'make zone-test-one DIR=packages/kits/AKit[/...] or DIR=packages/libs/ALib[/...] or DIR=packages/libs/BLib[/...], make test-one DIR=packages/kits/AKit[/...] or DIR=packages/libs/ALib[/...] or DIR=packages/libs/BLib[/...])'* ]]; then r=0; else r=1; fi
row "$r" "MOOT owns: both test targets name all three DIR choices"

PIN="$(cat <<'EOF'
You work for the AKit lane, in zone `packages/kits/AKit`, and nowhere else. Edit only files under `packages/kits/AKit`, plus your zone's own SPEC and INTERFACE in `docs/reference` or `docs/internal/reference` and their `docs/_public` copies. Build and test only through your zone's targets (make zone-test, make zone-test-one DIR=packages/kits/AKit[/...], make test-one DIR=packages/kits/AKit[/...]). Other zones' code compiles as your dependencies; you never edit it, test it, run its tests or build it on its own. When other code needs a change or a re-test, say so in your report (the lane sends Orc-Moot a NOTE naming the file and what it needs): its own lane does that work, and Nagatha's integration run tests the whole product. A guard refuses edits, builds and tests outside the zone.
EOF
)"
if [ "$MOOT_NO_OWNS" = "$PIN" ]; then r=0; else r=1; fi
row "$r" "MOOT no owns: full notice remains byte-identical"
if [[ "$NON_MOOT" == *'You work for the AKit lane, in zone `packages/kits/AKit`, `packages/libs/ALib`, `packages/libs/BLib`, and nowhere else.'* ]]; then r=0; else r=1; fi
row "$r" "non-MOOT control: zone notice names all three paths"
echo "== zone-guard-moot-owns: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
