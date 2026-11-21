"""Placement and row heights for the browser deck's two-column layout."""
import json
import random
import subprocess
import unittest

from conftest import integration_only
from deck_support import BASE_UI, JS, NODE, call_js, needs_node, snapshot


@integration_only
@needs_node
class PlaceTests(unittest.TestCase):
    def test_place(self):
        # (case, team box heights, detail box heights, the two columns of ('t' or 'd', index))
        rows = [
            ("teams outrun details", [5, 5, 5, 5, 5, 5], [3, 3],
             [[['t', 0], ['t', 1], ['t', 3], ['t', 5]], [['d', 0], ['d', 1], ['t', 2], ['t', 4]]]),
            ("details outrun teams", [4], [3, 3, 3, 3], [[['t', 0], ['d', 2]], [['d', 0], ['d', 1], ['d', 3]]]),
            ("both columns the same height", [3, 3], [2, 4], [[['t', 0], ['t', 1]], [['d', 0], ['d', 1]]]),
            ("no teams", [], [5, 2, 2, 4], [[['d', 0]], [['d', 1], ['d', 2], ['d', 3]]]),
            ("one team", [6], [4, 4, 4], [[['t', 0], ['d', 2]], [['d', 0], ['d', 1]]]),
            ("nothing", [], [], [[], []]),
            ("no details", [2, 2, 2], [], [[['t', 0], ['t', 2]], [['t', 1]]]),
        ]
        for case, teams, details, columns in rows:
            with self.subTest(case):
                self.assertEqual(call_js("place.js", "place", teams, details), columns)

    def test_each_index_once_and_in_column_order(self):
        rng = random.Random(467)
        for _ in range(40):
            teams = [rng.randint(1, 9) for _ in range(rng.randrange(7))]
            details = [rng.randint(1, 9) for _ in range(rng.randrange(7))]
            with self.subTest(teams=teams, details=details):
                columns = call_js("place.js", "place", teams, details)
                self.assertEqual(len(columns), 2)
                placed = [tuple(box) for column in columns for box in column]
                expected = ([('t', i) for i in range(len(teams))]
                            + [('d', i) for i in range(len(details))])
                self.assertCountEqual(placed, expected)
                for column in columns:
                    for kind in ('t', 'd'):
                        indices = [index for label, index in column if label == kind]
                        self.assertEqual(indices, sorted(indices))

    def test_input_arrays_are_not_mutated(self):
        script = (f"import {{ place }} from {json.dumps((JS / 'place.js').as_uri())};\n"
                  "const teams = [5, 5, 5, 5, 5, 5], details = [3, 3];\n"
                  "place(teams, details);\n"
                  "process.stdout.write(JSON.stringify([teams, details]));\n")
        done = subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout), [[5, 5, 5, 5, 5, 5], [3, 3]])


@integration_only
@needs_node
class RowsOfTests(unittest.TestCase):
    def test_rows_of(self):
        split = ('<div class="split" data-rows="8">'
                 '<div class="split-l">' + '<div class="row">left</div>' * 8 + '</div>'
                 '<div class="split-r">' + '<div class="row">right</div>' * 8 + '</div></div>')
        snap = snapshot()
        alpha = call_js("teamBox.js", "teamBox", snap["teams"][0], snap["at"], "alpha/orc", [], BASE_UI["motion"])
        # (case, markup, its height in rows)
        rows = [
            ("a split counts its taller column, not both", f'<section class="box">{split}</section>', 9.5),
            ("a row outside the split still counts",
             f'<section class="box">{split}<div class="row">outside</div></section>', 10.5),
            ("empty markup", "", 0),
            ("a box with three rows",
             '<section class="box k-edge x" data-panel="x"><header>Title</header><div class="body">'
             '<div class="row " title="a">a</div><div class="row wrap" title="b">b</div>'
             '<div class="row " title="c">c</div></div></section>', 4.5),
            ("agents, without a box edge", '<section class="agents" data-panel="agents">'
             '<div class="srow current">a</div><div class="mrow">b</div></section>', 2),
            ("the alpha team box", alpha, 5.5),
        ]
        for case, markup, height in rows:
            with self.subTest(case):
                self.assertEqual(call_js("rowsOf.js", "rowsOf", markup), height)
