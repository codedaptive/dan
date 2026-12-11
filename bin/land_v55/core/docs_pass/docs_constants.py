# docs_constants: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Two constants in one file: the section opens with them; FRONT_VERSION's one user (_version) comes later
# in load order, and EXTERNAL_MARK has two users (missing_file_refs, docs_pass).

# ---------------------------------------------------------------- the docs pass after landing (a and e; Bob, 2026-11-07)
# Bookkeeping, never a gate. After landing, record pending document levels and report missing file references in added
# Markdown; promotion stamps versions, dates and changelog entries in a docs-only work order. The zone's SPEC and
# INTERFACE move together; public API removals or changes imply MAJOR, and additions imply MINOR.

FRONT_VERSION = re.compile(r"^version:\s*v?(\d+)(?:\.(\d+))?(?:\.(\d+))?", re.M)
EXTERNAL_MARK = "<!-- external -->"     # on a Markdown line: its file names are not this repository's (moot #3901)
