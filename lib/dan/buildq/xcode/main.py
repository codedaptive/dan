import json
import re
from contextlib import contextmanager
from pathlib import Path

from dan.buildq.xcode.constants import LIB_TYPES, SKIP_ENV, cache_path
from dan.buildq.xcode.moot_scheme import moot_scheme
from dan.buildq.xcode.parse import parse
from dan.buildq.xcode.say import say
from dan.buildq.xcode.trait_defines import trait_defines
from dan.model.errors import GitError


def main(ports, argv):
    CAS = cache_path(ports)
    CAS_LIMIT = ports.env.get("MOOT_SWIFT_CAS_LIMIT", "40G")
    if len(argv) < 2:
        say("usage: swift-test-xcode <package dir> [swift test arguments]")
        return 2
    pkg = ports.files.resolve(argv[1])
    filters, skips, conds, parallel, build_only, asan = parse(argv[2:])
    try:
        root = Path(ports.git.root(str(pkg)) or pkg)
    except GitError:
        root = pkg
    dd = root / "DerivedData" / ("swift-test-asan" if asan else "swift-test")   # this worktree's own build output
    wd = pkg / ".swiftpm" / "xcode"                   # the folder xcodebuild compiles from
    ports.files.ensure_folder(CAS)
    scheme, no_tests = moot_scheme(ports, pkg, dd, build_only)
    # Three path mappings beside Xcode's own (which covers only Xcode, the SDK and the
    # toolchain): the top package's folder, the build output and the worktree. Without
    # them the compile commands differ by folder and nothing is reused.
    maps = [(wd, "/^wd"), (dd, "/^dd"), (root, "/^src")]
    swift_maps = " ".join(f"-scanner-prefix-map {p}={to}" for p, to in maps)
    clang_maps = " ".join(f"-fdepscan-prefix-map={p}={to}" for p, to in maps)
    settings = [
        "COMPILATION_CACHE_ENABLE_CACHING=YES", f"COMPILATION_CACHE_CAS_PATH={CAS}",
        f"COMPILATION_CACHE_LIMIT_SIZE={CAS_LIMIT}",
        "SWIFT_ENABLE_PREFIX_MAPPING=YES", "CLANG_ENABLE_PREFIX_MAPPING=YES",
        "SWIFT_ENABLE_EXPLICIT_MODULES=YES",
        # Plain DWARF: no dSYM bundle per test bundle (Bob, 2026-11-07); debug info is the same, the extra step goes.
        "DEBUG_INFORMATION_FORMAT=dwarf",
        # Library code gets the mappings; test bundles do not. A test that finds a fixture
        # beside its own source (URL(fileURLWithPath: #filePath), 206 test files) needs its
        # real path, and the mapping would compile in /^src/... instead. So each zone's own
        # test code compiles once per worktree, and every library comes from the cache.
        # MACH_O_TYPE is mh_bundle for test bundles, so MOOT_MAP_mh_bundle stays unset.
        "OTHER_SWIFT_FLAGS=$(inherited) $(MOOT_SWIFT_MAP_$(MACH_O_TYPE))",
        "OTHER_CFLAGS=$(inherited) $(MOOT_CLANG_MAP_$(MACH_O_TYPE))",
    ] + [f"MOOT_SWIFT_MAP_{t}={swift_maps}" for t in LIB_TYPES] + [f"MOOT_CLANG_MAP_{t}={clang_maps}" for t in LIB_TYPES]
    if conds:
        defs = trait_defines(ports, pkg, conds)
        ident = lambda n: re.sub(r"[^A-Za-z0-9_]", "_", n)
        settings.append("SWIFT_ACTIVE_COMPILATION_CONDITIONS=$(inherited) $(MOOT_TRAIT_DEFS_$(TARGET_NAME:c99extidentifier))")
        for tgt, names in defs.items():
            for xt in (tgt, f"{tgt}-product"):
                settings.append(f"MOOT_TRAIT_DEFS_{ident(xt)}=" + " ".join(names))
        say("traits " + ", ".join(conds) + ": " + "; ".join(f"{t} defines {' '.join(n)}" for t, n in defs.items()))
    # The committed Package.resolved, exactly: xcodebuild never resolves to other versions
    # (a resolution that drifted would rewrite Package.resolved in the tree) and stops with an
    # error when the file does not cover the package's dependencies.
    base = ["xcodebuild", "-scheme", scheme, "-destination", "platform=macOS", "-derivedDataPath", str(dd),
            "-skipPackagePluginValidation", "-onlyUsePackageVersionsFromResolvedFile"]
    if parallel:
        base += ["-parallel-testing-enabled", parallel]
    # Compile threads: the build queue's share for this job (codeteam-buildq sets CODETEAM_BUILD_JOBS), so builds
    # running together do not each take every core (Bob, 2026-11-07).
    if ports.env.get("CODETEAM_BUILD_JOBS", "").isdigit():
        base += ["-jobs", ports.env["CODETEAM_BUILD_JOBS"]]
    if asan:
        base += ["-enableAddressSanitizer", "YES"]
    env = dict(ports.env)
    for k, v in ports.env.items():
        if not k.startswith("TEST_RUNNER_") and k not in SKIP_ENV:
            env["TEST_RUNNER_" + k] = v
    # xcodebuild sets OS_ACTIVITY_DT_MODE=YES in test processes, which sends system log
    # lines to stderr (child processes inherit it), and a test that checks a child's stderr
    # exactly then fails. swift test leaves it unset; this turns it off the same way.
    # (OS_ACTIVITY_DT_MODE: SCHEME_XML in constants.py sets it to NO; a TEST_RUNNER_ value, even NO or
    # empty, leaves it set, and turning logging off instead broke a test that counts children.)
    say(f"xcodebuild test, scheme {scheme}, compile cache {CAS}" + (f", traits {' '.join(conds)}" if conds else ""))
    if not build_only and not filters and not skips:
        return ports.proc.run(base + ["test"] + settings, cwd=str(pkg), env=env, capture="inherit", stdin=None).returncode

    # Listing reserves stdout for identifiers. A filtered run uses the same build and enumeration.
    action = "build" if no_tests else "build-for-testing"
    listing = build_only == "list"
    rc = ports.proc.run(base + [action] + settings, cwd=str(pkg), env=env,
                        capture="stderr" if listing else "inherit", stdin=None).returncode
    if rc or build_only is True:
        return rc
    with scratch(ports.files) as td:
        out = Path(td) / "tests.json"
        rc = ports.proc.run(base + ["test-without-building", "-enumerate-tests", "-test-enumeration-style", "flat",
                                    "-test-enumeration-format", "json", "-test-enumeration-output-path", str(out)]
                            + settings, cwd=str(pkg), env=env, stdin=None).returncode
        try:
            data = json.loads(ports.files.read_text(out))
        except (OSError, ValueError):
            if listing:
                raise
            say(f"could not list the tests (xcodebuild exit {rc})")
            return rc or 1
        ids = [t["identifier"] for v in data.get("values", []) for t in v.get("enabledTests", [])]

        if listing:
            print("\n".join(ids))
            say(f"{len(ids)} tests")
            return 0

        def forms(i):   # Target/Suite/test as written, and as swift test names it (Target.Suite/test)
            parts = i.split("/")
            return {i, ".".join(parts[:-1]) + "/" + parts[-1] if len(parts) > 1 else i, i.replace("()", "")}

        def hit(i, pats):
            return any(re.search(p, f) for p in pats for f in forms(i))
        chosen = [i for i in ids if (not filters or hit(i, filters)) and not (skips and hit(i, skips))]
        if not chosen:
            say(f"filter matched none of {len(ids)} tests: " + " ".join(filters + [f'skip:{s}' for s in skips]))
            return 1
        only = Path(td) / "only.txt"
        ports.files.write_atomic(only, "\n".join(chosen) + "\n")
        say(f"running {len(chosen)} of {len(ids)} tests")
        return ports.proc.run(base + ["test-without-building", "-only-testing", f"@{only}"] + settings,
                              cwd=str(pkg), env=env, capture="inherit", stdin=None).returncode


@contextmanager
def scratch(files):
    folder = files.temporary_folder()
    try:
        yield folder
    finally:
        files.discard_folder(folder)
