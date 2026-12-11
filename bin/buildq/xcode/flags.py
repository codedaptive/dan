"""What one run of swift-test-xcode was asked for and found: parse sets BUILD_ONLY and ASAN, moot_scheme sets NO_TESTS,
and main reads all three. They live in this one module, read and set as flags.<NAME>, so every part sees the same
values."""

BUILD_ONLY = False
NO_TESTS = False      # a package with no test target: --build-only builds it (a root package of executables only)
ASAN = False
