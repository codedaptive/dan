TEST_ROUTE = "TEST:"
GIT_ROUTE = "GIT:"
CCWUJI_ROUTE = "CCWUJI:"
PKG_ROUTE = "PKG:"
LANE_ROUTE = "LANE:"
RUN_ROUTE = "RUN:"

# The JavaScript package managers and their runners: each walks up to the nearest project root and to any workspace
# file above it, and may install there, so every session codeteam starts (the orchestrator, designers, Kong and every
# lane) is held to a root and workspace files inside its walls (check_package_manager, mode_packages).
PACKAGE_MANAGERS = ("pnpm", "pnpx", "npm", "npx", "yarn", "yarnpkg", "bun", "bunx", "corepack")

# The runner's helpers that take a package or crate folder as their first argument
# (moot-test-xcode.py resolves it from the working folder).
DIR_HELPERS = ("moot-test-xcode.py", "test-times.py", "swift-test-xcode")
