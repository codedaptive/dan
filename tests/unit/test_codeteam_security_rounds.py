"""Select feature rounds touching configured security paths."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_security_rounds import security_rounds  # noqa: E402


def test_matching_any_entry_or_pattern_preserves_round_order_and_objects():
    first = ({"feature": "alpha"}, {"n": 1}, [
        {"wo": "a1", "zone": "A", "hash": "h1", "time": "t", "review": "before"},
        {"wo": "a2", "zone": "A", "hash": "h2", "time": "t", "review": "before"}])
    middle = ({"feature": "beta"}, {"n": 1}, [
        {"wo": "b", "zone": "B", "hash": "h3", "time": "t", "review": "before"}])
    last = ({"feature": "gamma"}, {"n": 2}, [
        {"wo": "c", "zone": "C", "hash": "h4", "time": "t", "review": "before"}])
    files = {"h1": ["docs/a.md"], "h2": ["auth/login.py"],
             "h3": ["docs/b.md"], "h4": ["secrets/key.txt"]}
    result = security_rounds([first, middle, last], ["auth/*.py", "secrets/*"], files.__getitem__)
    assert result == [
        ({"feature": "alpha"}, {"n": 1}, [
            {"wo": "a1", "zone": "A", "hash": "h1", "time": "t", "review": "before"},
            {"wo": "a2", "zone": "A", "hash": "h2", "time": "t", "review": "before"}]),
        ({"feature": "gamma"}, {"n": 2}, [
            {"wo": "c", "zone": "C", "hash": "h4", "time": "t", "review": "before"}])]
    assert result[0] is first and result[1] is last


def test_no_patterns_selects_no_rounds():
    started = [({"feature": "alpha"}, {"n": 1}, [
        {"wo": "a", "zone": "A", "hash": "h1", "time": "t", "review": "before"}])]
    assert security_rounds(started, [], lambda h: ["auth/login.py"]) == []


def test_none_hash_contributes_no_files_and_is_not_looked_up():
    started = [({"feature": "alpha"}, {"n": 1}, [
        {"wo": "a", "zone": "A", "hash": None, "time": "t", "review": "before"}])]
    def files_of(commit):
        assert commit is not None
        return ["auth/login.py"]
    assert security_rounds(started, ["auth/*"], files_of) == []


if __name__ == "__main__":
    failed = 0
    for name, test in list(globals().items()):
        if name.startswith("test_") and callable(test):
            try:
                test()
                print(f"  PASS {name}")
            except Exception as exc:
                failed += 1
                print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{failed} failed" if failed else "all passed")
    sys.exit(1 if failed else 0)
