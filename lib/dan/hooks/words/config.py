# Routing prefixes and command families. Session settings are supplied by the caller.
# A test-route refusal starts with this, so mode_pretool prints it as the test guard's text.
TEST_ROUTE = "TEST:"
GIT_ROUTE = "GIT:"   # a git zone-ref refusal printed as its own text, not as "outside zone"
# A ccwuji refusal (check_ccwuji, and check_ccwuji_landing, which reaches packages_only sessions too: mode_packages
# strips it as well) starts with this: printed as its own text, not as "in another lane's folder".
CCWUJI_ROUTE = "CCWUJI:"
# A package-manager, disk-space (du, df), test-runner (tests_via_jin_refusal), unreadable-input (decide, mode_packages),
# ccjin receipt (jin_write) or workshop-file or request-folder SPEC/INTERFACE (check_write, check_git, through
# workshop_refusal and docs_files_refusal) refusal starts with this: printed as its own text.
PKG_ROUTE = "PKG:"

# The JavaScript package managers and their runners: each walks up to the nearest project root and to any workspace
# file above it, and may install there, so every session codeteam starts (the orchestrator, designers, Kong and every
# lane) is held to a root and workspace files inside its walls (check_package_manager, mode_packages).
PACKAGE_MANAGERS = ("pnpm", "pnpx", "npm", "npx", "yarn", "yarnpkg", "bun", "bunx", "corepack")

# The runner's helpers that take a package or crate folder as their first argument
# (moot-test-xcode.py resolves it from the working folder).
DIR_HELPERS = ("moot-test-xcode.py", "test-times.py", "swift-test-xcode")
