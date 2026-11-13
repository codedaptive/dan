#!/opt/homebrew/bin/python3 -u
"""Stage 7 promotion against a real team folder: the manifest, findings and validation results are files written in a
temp folder, so it is an integration test; git is faked. The harness (`cl`, `team_at`, `put_findings`, `Refs`,
`ancestor`, `promoting`) is the unit file's, loaded here by path."""
import importlib.machinery
import importlib.util
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("land_v54_unit", str(ROOT / "tests" / "unit" / "land-v54.py"))
spec = importlib.util.spec_from_loader(loader.name, loader)
unit = importlib.util.module_from_spec(spec)
loader.exec_module(unit)
cl = unit.cl
team_at = unit.team_at
put_findings = unit.put_findings
Refs = unit.Refs
ancestor = unit.ancestor
promoting = unit.promoting


def test_stage7_refuses_unfixed_failure_then_promotes_once_fixed_at_or_before_C():
    finding = {"id": "w#1", "test": "A", "Ms": ["M"], "state": "open"}
    assert cl.unfixed_failures("C", [finding], {}, ancestor) == ["w#1"]
    assert cl.unfixed_failures("C", [dict(finding, state="closed", closed_at="F")], {}, ancestor) == []
    assert cl.unfixed_failures("C", [dict(finding, state="closed", closed_at="F2")], {}, ancestor) == ["w#1"]
    # Bob, 2026-11-11 (Q-49): a dropped test failure holds nothing.
    assert cl.unfixed_failures("C", [dict(finding, state="dropped", reason="duplicate of w#0")], {}, ancestor) == []
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp)); refs = Refs(); put_findings(team, [finding])
        with promoting(team, refs):
            try:
                cl.stage7(team, "C")
            except cl.PromotionRefused as exc:
                assert "w#1" in str(exc)
            else:
                raise AssertionError("unfixed failure at M must refuse C")
            assert refs.refs["main"] == "B"
            put_findings(team, [dict(finding, state="closed", closed_at="F")])
            assert cl.stage7(team, "C") == "C"
            assert refs.refs["main"] == "C"


if __name__ == "__main__":
    import inspect
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                print(f"  PASS {name}")
            except Exception as ex:          # report every case, then fail once
                failed += 1
                print(f"  FAIL {name}: {type(ex).__name__}: {ex}")
    print("all passed" if not failed else f"{failed} failed")
    raise SystemExit(1 if failed else 0)
