TEST_ROUTE = "TEST:"
OWNER_ROUTE = "OWNER:"
CREW_ROUTE = "CREW:"
GIT_ROUTE = "GIT:"
CCWUJI_ROUTE = "CCWUJI:"
PKG_ROUTE = "PKG:"
ROUTES = (TEST_ROUTE, OWNER_ROUTE, CREW_ROUTE, GIT_ROUTE, CCWUJI_ROUTE, PKG_ROUTE)

PACKAGE_MANAGERS = ("pnpm", "pnpx", "npm", "npx", "yarn", "yarnpkg", "bun", "bunx", "corepack")

# The runner's helpers that take a package or crate folder as their first argument
# (moot-test-xcode.py resolves it from the working folder).
DIR_HELPERS = ("moot-test-xcode.py", "test-times.py", "swift-test-xcode")
