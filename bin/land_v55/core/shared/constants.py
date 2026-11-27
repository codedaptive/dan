# constants: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Several constants in one file: CONFLICT, GATE, REFUSED are one statement.

TRAILER = "Landed-By: codeteam land-one"
MADE_BY = "Made-By: codeteam-land"
LAND_TOOL_ENV = "CODETEAM_LAND_TOOL"
# Build output a new work order tree is warm-cloned with: only folders lanes build into (zone.mk's WARM_DIRS is
# cargo-target). Never `target`: lanes and, for a CODETEAM_CARGO_TARGET=1 team, the landing tool's own builds
# (D488) go to cargo-target/; a clone's target/ is other cargo output, and each clone pinned a 30 GB generation of
# land/itest's (tessera #3905, 2026-11-12: the disk filled).
WARM_DIRS = ("cargo-target", ".build", "node_modules")
# Build output the ZIT root walk skips (zit_passes): zone.mk's CLEAN_DIRS plus node_modules, whose tests are its dependencies', not the zone's.
BUILD_OUTPUT_DIRS = ("cargo-target", "target", ".build", "DerivedData", "node_modules")
CONFLICT, GATE, REFUSED = 2, 3, 5
# The folder under team.dir holding each zone's security findings from joined request folders, filed at its publish.
SECURITY_HELD_DIR = "security-held"
NOT_MOVED = "not moved to v5.4: run migrate-v54"
