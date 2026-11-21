"""The deck page's keys (web/js/keys.js): handleKey under node over the golden fixture. Every case needs node, so
the class is integration (rule 11) and skips without node."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

from conftest import integration_only

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import BASE_UI, JS, NODE, call_js, needs_node, snapshot  # noqa: E402


@integration_only
@needs_node
class HandleKeyTests(unittest.TestCase):
    def test_handle_key(self):
        # (key, ui before, what the result shows: "action", else a field of its ui)
        rows = [
            ("j", {}, {"cursor": 1}), ("j", {"cursor": 3}, {"cursor": 3}),
            ("ArrowDown", {}, {"cursor": 1}), ("ArrowDown", {"cursor": 3}, {"cursor": 3}),
            ("k", {"cursor": 2}, {"cursor": 1}), ("k", {}, {"cursor": 0}),
            ("ArrowUp", {"cursor": 2}, {"cursor": 1}), ("ArrowUp", {}, {"cursor": 0}),
            ("Enter", {"cursor": 1}, {"expanded": ["alpha/a"]}),
            ("Enter", {"cursor": 1, "expanded": ["alpha/a"]}, {"expanded": []}),
            ("a", {}, {"allAgents": True}), ("a", {"allAgents": True}, {"allAgents": False}),
            # Bob, Q-deck-t (b), 2026-11-16: t shows the team's agents; shift-T (D528's key) does nothing now.
            ("t", {}, {"teamAgents": True}), ("t", {"teamAgents": True}, {"teamAgents": False}),
            ("T", {}, {"teamAgents": False}),
            ("t", {"allAgents": True}, {"teamAgents": True, "allAgents": False}),
            ("a", {"teamAgents": True}, {"allAgents": True, "teamAgents": False}),
            ("t", {"teamFilter": "beta"}, {"teamFilter": "beta"}),
            ("f", {"teamFilter": None, "cursor": 2}, {"teamFilter": "alpha", "cursor": 0}),
            ("f", {"teamFilter": "alpha", "cursor": 0}, {"teamFilter": "beta", "cursor": 0}),
            ("f", {"teamFilter": "beta", "cursor": 0}, {"teamFilter": "gamma", "cursor": 0}),
            ("f", {"teamFilter": "gamma", "cursor": 0}, {"teamFilter": None, "cursor": 0}),
            ("d", {}, {"action": "disk-now"}),
        ] + [(key, {"cursor": 1}, {"action": None, "cursor": 1}) for key in ("x", "q", "Escape")]
        for key, ui, shows in rows:
            with self.subTest(key=key, ui=ui):
                result = call_js("keys.js", "handleKey", key, {**BASE_UI, **ui}, snapshot())
                got = {name: result["action"] if name == "action" else result["ui"][name] for name in shows}
                # The types too, so 1 never stands in for True.
                self.assertEqual({k: (v, type(v)) for k, v in got.items()},
                                 {k: (v, type(v)) for k, v in shows.items()})

    def test_input_is_not_mutated(self):
        script = (f"import {{ handleKey }} from {json.dumps((JS / 'keys.js').as_uri())};\n"
                  f"const snap = {json.dumps(snapshot())};\n"
                  f"const ui = {json.dumps(BASE_UI)};\n"
                  "const before = JSON.stringify(ui);\n"
                  "for (const key of ['j', 'k', 'Enter', 'a', 'T', 't', 'd']) handleKey(key, ui, snap);\n"
                  "process.stdout.write(JSON.stringify(JSON.stringify(ui) === before));\n")
        done = subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, text=True,
                              timeout=60)
        self.assertEqual(done.stdout, "true", done.stderr)


if __name__ == "__main__":
    unittest.main()
