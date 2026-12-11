# step_patterns: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Three patterns in one file: stopped_by and queued_seconds read them as one set of step-output matchers.

# What stops a step that is the machine, not its tests, in the order they are judged: a full disk, as each tool
# says it (the C library's words for git, the shell and Swift, Python's [Errno 28], Rust's (os error 28), the
# errno's name; Orc-Moot #4108, D402), then an error from Xcode's shared compile cache, which a full disk can cause:
# a tagged error ("cannot create CAS filesystem ... [#CompilationCaching]", Orc-Moot #4125), a stored result that
# cannot be read back or replaced ("CAS error: unsupported compile result schema found", "failed to update cache: cache
# poisoned for ...", Orc-Moot #4138) (D406).
STOPS = (("disk", re.compile(r"No space left on device|\[Errno 28\]|\(os error 28\)|\bENOSPC\b")),
         ("cache", re.compile(r"error: (?:[^\n]*\[#CompilationCaching\]|failed to update cache: cache poisoned|CAS error:)")))
# A test run that finished prints its summary: Swift Testing's "Test run with N tests ... passed/failed", XCTest's
# "Executed N tests" (N at least 1: xcodebuild prints 0 for a bundle of Swift Testing tests), cargo's "test result:",
# pytest's "N failed ... in Ns". Its failures are the tests', whatever the compile cache said while it built (Orc-Moot
# #4239, D443: two "cache poisoned" lines, then 1409 tests ran and two failed). xcodebuild's "** TEST FAILED **" is
# no such line: it prints it when the build fails too.
TESTS_RAN = re.compile(r"Test run with \d+ tests?\b[^\n]* (?:passed|failed)|Executed [1-9]\d* tests?, with \d+ failures?"
                       r"|^test result: |\b\d+ (?:passed|failed)\b[^\n]* in [\d.]+s", re.M)


# zone-tool's line before a queue job's summary (print_done): how long the job waited for the build queue (D433).
QUEUED = re.compile(r"^zone-tool: queued (\d+) s, ran \d+ s \(job [^)\n]+\)\nzone-test: ", re.M)
