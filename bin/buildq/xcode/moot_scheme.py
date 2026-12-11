import json
import subprocess
import sys

from buildq.xcode import flags
from buildq.xcode.constants import FALLBACK, REF, SCHEME_XML
from buildq.xcode.say import say


def moot_scheme(pkg, dd):
    """Our own scheme for the package, in its git-ignored .swiftpm folder: it builds every
    target (as Xcode's automatic <Name>-Package scheme does, so executables the tests run
    sit beside the test bundles) and runs every test target with OS_ACTIVITY_DT_MODE unset,
    as swift test runs them. xcodebuild's automatic scheme sets it to YES, which mirrors
    system log lines into the test process's stderr (a test checking stderr then fails).
    Written only when it changes; `make clean` removes .swiftpm and it is written again."""
    manifest = pkg / "Package.swift"
    cache = dd / "moot-schemes.json"
    key = f"{pkg}:{manifest.stat().st_mtime_ns}:v2"
    try:
        known = json.loads(cache.read_text())
    except (OSError, ValueError):
        known = {}
    name = known.get(key)
    path = pkg / ".swiftpm" / "xcode" / "xcshareddata" / "xcschemes"
    if name and (path / f"{name}.xcscheme").exists():
        flags.NO_TESTS = known.get(key + ":no-tests", False)
        if flags.NO_TESTS and flags.BUILD_ONLY is not True:
            say(f"{pkg.name} has no test target")
            sys.exit(FALLBACK)
        return name
    r = subprocess.run(["swift", "package", "dump-package"], cwd=pkg, capture_output=True, text=True)
    if r.returncode:
        say(f"swift package dump-package failed in {pkg}")
        sys.exit(FALLBACK)
    d = json.loads(r.stdout)
    targets = [t for t in d.get("targets", []) if t.get("type") in ("regular", "executable", "test")]
    tests = [t["name"] for t in targets if t["type"] == "test"]
    if not tests and flags.BUILD_ONLY is not True:
        say(f"{pkg.name} has no test target")
        sys.exit(FALLBACK)
    flags.NO_TESTS = not tests      # --build-only on a package of executables (forge v2's root, 2026-11-08): a plain build
    name = f"MootTest-{d.get('name', pkg.name)}"
    builds = "\n".join(
        f'         <BuildActionEntry buildForTesting = "YES" buildForRunning = "{"NO" if t["type"] == "test" else "YES"}" '
        f'buildForProfiling = "NO" buildForArchiving = "NO" buildForAnalyzing = "NO">\n'
        f'            <BuildableReference {REF.format(n=t["name"])}>\n            </BuildableReference>\n'
        f'         </BuildActionEntry>' for t in targets)
    testables = "\n".join(
        f'         <TestableReference skipped = "NO">\n            <BuildableReference {REF.format(n=n)}>\n'
        f'            </BuildableReference>\n         </TestableReference>' for n in tests)
    path.mkdir(parents=True, exist_ok=True)
    (path / f"{name}.xcscheme").write_text(SCHEME_XML.format(builds=builds, tests=testables))
    known[key] = name
    known[key + ":no-tests"] = flags.NO_TESTS
    dd.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(known))
    return name
