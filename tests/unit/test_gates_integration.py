#!/opt/homebrew/bin/python3 -u
"""gates_integration (tests/validation/gates_integration.py): integration-rerun's test of whether a file gates on
group integration. A gate held only in quoted test data does not count; a real one counts in any file (validation#19,
Kong rerun-gate-data#1)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests" / "validation"))
from gates_integration import gates_integration

REAL = 'import os\nif os.environ.get("CODETEAM_TEST_GROUP") != "integration":\n    raise SystemExit(0)\n'
QUOTED = ("def test_marker():\n"
          "    lines = ['pytestmark = gate(os.environ.get(\"CODETEAM_TEST_GROUP\") == \"integration\")']\n"
          "    other = {'tests/test_y.py': (['CODETEAM_TEST_GROUP == \"integration\"'], [])}\n")


def test_a_real_gate_beside_quoted_ones_counts():
    # The validation#19 file shape with a real gate added: Kong's mutant, which a by-name exemption hid.
    assert gates_integration("tests/unit/test_codeteam_test_moves.py", QUOTED + REAL) is True


def test_gates_held_only_in_quoted_data_do_not_count():
    assert gates_integration("tests/unit/test_codeteam_test_moves.py", QUOTED) is False


def test_a_real_gate_in_any_other_file_counts():
    assert gates_integration("tests/unit/test_new.py", REAL) is True


def test_the_pytestmark_form_counts():
    text = 'import os\npytestmark = gate(os.environ.get("CODETEAM_TEST_GROUP") == "integration")\n'
    assert gates_integration("tests/x/test_y.py", text) is True


def test_a_unit_gate_does_not_count():
    assert gates_integration("tests/x/test_y.py", REAL.replace('"integration"', '"unit"')) is False


def test_a_shell_script_reading_the_group_counts():
    assert gates_integration("tests/x/run-it.sh", 'case "${CODETEAM_TEST_GROUP:-unit}" in\n') is True


def test_a_python_file_that_does_not_tokenize_is_judged_on_its_whole_text():
    assert gates_integration("tests/x/broken.py", 'x = """\n' + REAL) is True


def test_other_files_never_gate():
    assert gates_integration("tests/x/notes.md", REAL) is False


if __name__ == "__main__":
    failed = 0
    for name, test in sorted(globals().items()):
        if name.startswith("test_") and callable(test):
            try:
                test()
                print(f"PASS {name}")
            except Exception as exc:
                failed += 1
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{failed} failed" if failed else "all passed")
    sys.exit(bool(failed))
