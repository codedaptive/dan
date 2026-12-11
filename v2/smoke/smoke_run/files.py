"""FILES: the made-up project a smoke run starts from, path -> text. Its own file: run_smoke's file would pass
150 lines with it."""
import textwrap

FILES = {
    "README.md": "# smoke project\n\nA made-up repo for codeteam v2 smoke runs. Zones: zones/alpha, zones/beta.\n",
    "Makefile": textwrap.dedent("""\
        .PHONY: help test test-one
        help:
        \t@echo "make test | make test-one DIR=<zone>"
        test:
        \t@python3 -m unittest discover -s zones -t . -p 'test_*.py'
        test-one:
        \t@test -n "$(DIR)" || { echo "test-one: set DIR"; exit 2; }
        \t@python3 -m unittest discover -s $(DIR) -t . -p 'test_*.py'
        """),
    ".gitignore": "__pycache__/\n*.pyc\n",
    "zones/__init__.py": "", "zones/alpha/__init__.py": "", "zones/beta/__init__.py": "",
    "zones/alpha/calc.py": textwrap.dedent('''\
        """Arithmetic helpers (ALPHA_SPEC.md)."""


        def add(a, b):
            """Return a + b."""
            return a + b


        def mean(values):
            """Return the arithmetic mean of a non-empty list of numbers."""
            return sum(values) / len(values)
        '''),
    "zones/alpha/test_calc.py": textwrap.dedent('''\
        import unittest
        from zones.alpha import calc


        class CalcTests(unittest.TestCase):
            def test_add(self):
                self.assertEqual(calc.add(2, 3), 5)

            def test_mean(self):
                self.assertEqual(calc.mean([1, 2, 3]), 2)
        '''),
    "zones/beta/report.py": textwrap.dedent('''\
        """Reports over numbers (BETA_SPEC.md)."""
        from zones.alpha import calc


        def summary(values):
            """One line: count and mean."""
            return f"{len(values)} values, mean {calc.mean(values):g}"
        '''),
    "zones/beta/test_report.py": textwrap.dedent('''\
        import unittest
        from zones.beta import report


        class ReportTests(unittest.TestCase):
            def test_summary(self):
                self.assertEqual(report.summary([2, 4]), "2 values, mean 3")
        '''),
    "docs/reference/ALPHA_SPEC.md": textwrap.dedent("""\
        # ALPHA SPEC

        1. `add(a, b)` returns a + b.
        2. `mean(values)` returns the arithmetic mean. For an empty list it raises `ValueError("mean of no values")`.
        3. `median(values)` returns the middle value of the sorted list; for an even count, the mean of the two middle values. For an empty list it raises `ValueError("median of no values")`.
        """),
    "docs/reference/BETA_SPEC.md": textwrap.dedent("""\
        # BETA SPEC

        1. `summary(values)` returns `"<n> values, mean <m>"` with `<m>` formatted by `:g`.
        2. For an empty list, `summary` returns `"no values"` (it never raises).
        3. `summary` also reports the median once alpha provides it: `"<n> values, mean <m>, median <d>"`.
        """),
}
