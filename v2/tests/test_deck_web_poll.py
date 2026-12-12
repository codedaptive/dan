"""The deck browser's snapshot polling cycle."""
import json
import subprocess
import unittest

from conftest import integration_only
from deck_support import JS, NODE, needs_node


@integration_only
@needs_node
class PollTests(unittest.TestCase):
    def test_poll(self):
        script = f'import {{ poll }} from {json.dumps((JS / "poll.js").as_uri())};\n' + """
const timers = [], snapshots = [];
const env = {
  fetch: (url, options) => process.argv[1] === "abort"
    ? new Promise((resolve, reject) => options.signal.addEventListener("abort", () => reject(new Error("aborted"))))
    : process.argv[1] === "never settles"
      ? new Promise(() => {})
      : Promise.resolve({ok: true, json: async () => ({at: 123, teams: ["alpha"]})}),
  setTimeout: (fn, ms) => { timers.push({fn, ms}); return timers.length; },
  clearTimeout: () => {},
  AbortController,
  hidden: () => false,
  interval: 2000,
  timeout: 10000,
  onSnapshot: next => snapshots.push(next),
};
const cycle = poll(env);
if (process.argv[1] !== "ok") timers.find(timer => timer.ms === 10000).fn();
await cycle;
console.log(JSON.stringify({delays: timers.map(timer => timer.ms), snapshots}));
"""
        for case, expected in (("abort", []), ("ok", [{"at": 123, "teams": ["alpha"]}]), ("never settles", [])):
            with self.subTest(case=case):
                done = subprocess.run([NODE, "--input-type=module", "-e", script, case],
                                      capture_output=True, text=True, timeout=10)
                self.assertEqual(done.returncode, 0, done.stderr)
                result = json.loads(done.stdout)
                self.assertIn(2000, result["delays"])
                self.assertEqual(result["snapshots"], expected)
