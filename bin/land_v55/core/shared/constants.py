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
# The build output a request folder's cut clones from its zone folder: where codeteam's tools build at a tree's root
# (swift-test-xcode's DerivedData; cargo-target, which codeteam-slot sets as CARGO_TARGET_DIR only in a
# CODETEAM_CARGO_TARGET=1 team).
FOLDER_WARM_DIRS = ("DerivedData", "cargo-target")
BUILD_OUTPUT_DIRS = ("cargo-target", "target", ".build", "node_modules")
CONFLICT, GATE, REFUSED = 2, 3, 5
NOT_MOVED = "not moved to v5.4: run migrate-v54"
