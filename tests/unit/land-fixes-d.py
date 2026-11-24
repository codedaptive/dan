#!/opt/homebrew/bin/python3 -u
"""Check landing zone walls, zone-test records, docs-only duplicate entries, and union-log rules.

Throwaway folders only; codeteam-land's import-time launchctl call is faked.
"""
import importlib
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl")

W = Path(tempfile.mkdtemp(prefix="land-fixes-d-"))
fails = 0


def t(label, cond, detail=""):
    global fails
    print(("  PASS " if cond else "  FAIL ") + label + ("" if cond else f"  [{detail}]"))
    fails += not cond


print("== walls ask about the landing's own zone (#1885)")
team = SimpleNamespace(zones={"data": ["."], "training": ["."], "A": ["pkg/A"]})
t("a file in two whole-repo zones is inside the second one too", cl.in_zone(team, "x.py", "training"))
t("a file outside a path zone is outside it", not cl.in_zone(team, "x.py", "A"))

print("== a step whose zone-test records all passed passes (#1981)")
rec = W / ".test-record-1.json"
rec.write_text(json.dumps({"result": "PASS"}))
out = f"lines\nzone-test: PASS (exit 0); record {rec}\n"
t("named PASS records count as a pass", cl.records_pass(out))
rec.write_text(json.dumps({"result": "FAIL"}))
t("a record that says FAIL does not", not cl.records_pass(out))
t("output naming no record does not", not cl.records_pass("FAIL something\n"))
rec.write_text(json.dumps({"result": "PASS"}))
t("a step with any output after its last record does not (Kong F-4)",
  not cl.records_pass(out + "some later command's silent output\n"))
t("a step that failed after its last record does not (Kong F-1)",
  not cl.records_pass(out + "make: *** [zone-test-one] Error 2\n"))

print("== docs-only integration accepts duplicate numbered entries")
(W / "docs").mkdir()
(W / "docs" / "RULINGS.md").write_text("## R-2. two\n\n## R-2. again\n")
(W / "v2").mkdir()
(W / "v2" / "DECISIONS.md").write_text("249. **b** y\n249. **b** z\n")
try:
    result = cl.check_integration(SimpleNamespace(), {"tree": W, "files": []}, True)
except SystemExit as exc:
    result = f"SystemExit({exc.code})"
t("duplicate rulings and decisions pass docs-only integration", result == [], result)

print("== the union-log block keeps a team's own rules (#1891)")
common = W / "git"
(common / "info").mkdir(parents=True)
(common / "info" / "attributes").write_text("*.png binary\n")
cl.install_union_logs(common)
f = common / "info" / "attributes"
f.write_text(f.read_text() + "NOTES.md merge=union\n")
cl.install_union_logs(common)
txt = f.read_text()
t("a team's own union rule after codeteam's block stays", "NOTES.md merge=union" in txt and "*.png binary" in txt, txt)
t("codeteam's block is written once, without RULINGS.md or DECISIONS.md",
  txt.splitlines().count("CHANGELOG.md merge=union") == 1
  and "RULINGS.md" not in txt and "DECISIONS.md" not in txt, txt)

print(f"\n{'all passed' if not fails else f'{fails} failed'}  ({W})")
sys.exit(1 if fails else 0)
