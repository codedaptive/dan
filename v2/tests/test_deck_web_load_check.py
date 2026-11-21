"""The deck reports page-code failures while its initial placeholder is present."""
import json
import subprocess

import pytest

from conftest import integration_only
from deck_support import Elements, JS, NODE, WEB, needs_node


# The command the recovery message tells the reader to run: what the test asserts of that message.
RESTART = "codeteam2 deck --web"
WAITING = "codeteam deck: waiting for the first snapshot…"


@integration_only
def test_index_loads_classic_check_before_main_module():
    elements = Elements((WEB / "index.html").read_text(encoding="utf-8")).found
    scripts = [el for el in elements if el["tag"] == "script"]
    checks = [el for el in scripts if el["attrs"].get("src") == "/js/loadCheck.js"]
    mains = [el for el in scripts if el["attrs"].get("src") == "/js/main.js"]
    assert len(checks) == len(mains) == 1
    assert checks[0]["attrs"].get("type", "").lower() != "module"
    assert mains[0]["attrs"].get("type") == "module"
    assert checks[0]["start"] < mains[0]["start"]


def run_classic(event=None, waiting=True):
    source = (JS / "loadCheck.js").read_text(encoding="utf-8")
    script = r"""
const vm = require('node:vm');
let input = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', chunk => { input += chunk; });
process.stdin.on('end', () => {
  const args = JSON.parse(input);
  const listeners = [];
  const selectors = [];
  const placeholder = args.waiting ? {textContent: args.initial} : null;
  const window = {
    addEventListener: (type, fn, capture) => listeners.push({type, fn, capture}),
    location: {href: 'http' + '://127.0.0.1:8770/'}
  };
  const document = {querySelector: selector => {
    selectors.push(selector);
    return selector === '#deck .waiting' ? placeholder : null;
  }};
  const context = vm.createContext({window, document, URL, location: window.location});
  vm.runInContext(args.source, context, {filename: 'loadCheck.js'});
  if (args.event !== null) {
    const listener = listeners.find(item => item.type === 'error');
    if (listener) listener.fn(args.event);
  }
  process.stdout.write(JSON.stringify({
    listeners: listeners.map(({type, capture}) => ({type, capture})),
    selectors,
    text: placeholder && placeholder.textContent
  }));
});
"""
    done = subprocess.run(
        [NODE, "-e", script],
        input=json.dumps({"source": source, "event": event, "waiting": waiting, "initial": WAITING}),
        capture_output=True, text=True, timeout=60,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


ERROR_LISTENER = [{"type": "error", "capture": True}]
PAGE = "http" + "://127.0.0.1:8770"


@integration_only
@needs_node
@pytest.mark.parametrize(("event", "waiting", "text", "queried"), [
    (None, True, WAITING, None),
    ({"target": {"tagName": "SCRIPT"}}, True, RESTART, True),
    ({"filename": f"{PAGE}/js/teamsRow.js"}, True, RESTART, True),
    ({"target": {"tagName": "LINK"}}, True, WAITING, None),
    ({"filename": f"{PAGE}/other/teamsRow.js"}, True, WAITING, None),
    ({"target": {"tagName": "SCRIPT"}}, False, None, True),
], ids=["no error", "script resource", "page module file", "link resource", "file outside js",
        "script after the placeholder is gone"])
def test_load_check(event, waiting, text, queried):
    """One capturing window error listener; a script or page-module error replaces the placeholder with the
    recovery message naming RESTART (and does not throw once the placeholder is gone); any other error leaves it."""
    result = run_classic(event, waiting)
    assert result["listeners"] == ERROR_LISTENER
    if text == RESTART:
        assert result["text"] != WAITING and RESTART in result["text"]
    else:
        assert result["text"] == text
    if queried:
        assert "#deck .waiting" in result["selectors"]
