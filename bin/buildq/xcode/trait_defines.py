import json
import subprocess
import sys

from buildq.xcode.constants import FALLBACK
from buildq.xcode.say import say


def trait_defines(pkg, extra):
    """{target: [names]} that the requested non-default traits define, read from the
    package's own manifest, so xcodebuild compiles exactly what swift test --traits would.
    xcodebuild applies a package's default traits itself (GeniusLocusKit: 1,911 of 1,918
    tests, every migration target), but has no option for any other trait. A trait that
    does more than define names (links a target or product, passes traits to a dependency,
    sets other settings) has no xcodebuild form: exit 87, swift test runs."""
    r = subprocess.run(["swift", "package", "dump-package"], cwd=pkg, capture_output=True, text=True)
    if r.returncode:
        say("swift package dump-package failed")
        sys.exit(FALLBACK)
    d = json.loads(r.stdout)
    enables = {t["name"]: t.get("enabledTraits") or [] for t in d.get("traits", [])}
    on, todo = set(), list(extra)
    while todo:                                   # a trait can enable others
        t = todo.pop()
        if t not in on:
            if t not in enables:
                say(f"trait {t!r} is not declared by {pkg.name}")
                sys.exit(FALLBACK)
            on.add(t)
            todo += enables[t]
    hit = lambda cond: bool(set((cond or {}).get("traits") or []) & on)
    defs = {}
    for tgt in d.get("targets", []):
        for dep in tgt.get("dependencies", []):
            if "traits" in json.dumps(dep) and any(t in json.dumps(dep) for t in on):
                say(f"trait {sorted(on)} links a dependency of target {tgt['name']}")
                sys.exit(FALLBACK)
        for st in tgt.get("settings", []):
            if not hit(st.get("condition")):
                continue
            kind = st.get("kind", {})
            if st.get("tool") == "swift" and "define" in kind:
                defs.setdefault(tgt["name"], []).append(kind["define"]["_0"])
            else:
                say(f"trait {sorted(on)} sets {list(kind)} on {tgt['name']}")
                sys.exit(FALLBACK)
    for dep in d.get("dependencies", []):
        if any(t in json.dumps(dep.get("traits", "")) for t in on):
            say(f"trait {sorted(on)} passes traits to a dependency")
            sys.exit(FALLBACK)
    return defs
