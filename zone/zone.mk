# Zone targets for a monorepo. codeteam's launch script exports
# MAKEFILES=<codeteam>/zone/zone.mk, so make reads this file in every worktree.
# A repo Makefile may also include it: -include $(CODETEAM_HOME)/zone/zone.mk
# The launch script sets CODETEAM_HOME and CODETEAM_ZONE (the zone's path in the repo).
ifndef ZONE_MK_LOADED
ZONE_MK_LOADED := 1
# ZONE_TEST runs the zone's tests; the default runs the Swift package and the Rust crate.
ZONE        ?= $(CODETEAM_ZONE)
# Every target runs from the worktree root, so it works from any folder in it.
ZONE_ROOT   := $(shell git rev-parse --show-toplevel 2>/dev/null || pwd)
ZONE_TOOL   ?= $(CODETEAM_HOME)/bin/zone-tool
ZONE_TEST   ?= $(MAKE) --no-print-directory -C $(ZONE_ROOT) test-one DIR=$(ZONE) && $(MAKE) --no-print-directory -C $(ZONE_ROOT) test-one DIR=$(ZONE)/rust
EXCHANGE    ?= $(CODETEAM_EXCHANGE)
WARM_FROM   ?= $(or $(CODETEAM_SWT),$(EXCHANGE))
# Copied in by warm (APFS copy-on-write: near-instant, no extra disk until a file changes).
# A Rust build folder stays valid when copied; a Swift one does not (SwiftPM ties a build
# to its folder), so Swift is warmed by building through Xcode's compile cache instead
# (BUILD-REBUILD 2.2/2.3, 2026-10-23).
WARM_DIRS   ?= cargo-target
# graft (Bob, 2026-10-28; REPORT-graft-performance-2026-10-28): a request worktree builds its own graph of the
# zone instead of copying the standing worktree's whole-repo graph. Zone graph: ~20 s build, ~8 MB, refresh ~2 s;
# whole-repo graph: 570 MB, every refresh 1-4 min. Cross-zone callers stay in the standing worktree's full graph.
# Widen with more dirs (space-separated), e.g. GRAFT_SCOPE="packages/kits/CorpusKit packages/kits/GeniusLocusKit".
# A lane with no zone (CODETEAM_ZONE empty or ".") still copies the full graph.
GRAFT_SCOPE ?= $(ZONE)
# zone-test options (zone-tool test --help): empty runs as before. Planned default:
# --cached --single --timeout 5400. Override one run with `make zone-test ZONE_TEST_FLAGS=`.
ZONE_TEST_FLAGS ?=

.PHONY: zone-test zone-test-one zone-test-status warm

# A recipe line that names $(MAKE) runs even under make -n, -t or -q, so without this
# guard `make -n zone-test-one` would run zone-tool, whose inner make only prints and
# exits 0, and file a PASS record that --cached then replays (GR1, 2026-10-25). Same
# logic as the moot root Makefile's zone_skip_no_exec: it reads MAKEFLAGS as GNU make
# 3.81 writes it, stops at "--" or the first VAR=value, and counts n, t or q only in
# the leading undashed flag word or a single-dash word.
zone_skip_no_exec = skip=; first=1; for w in $$MAKEFLAGS; do case "$$w" in --|*=*) break;; --just-print|--dry-run|--recon|--touch|--question) skip=1;; --*) ;; -*[ntq]*) skip=1;; [!-]*[ntq]*|[ntq]*) test -n "$$first" && skip=1;; esac; first=; done; if test -n "$$skip"; then echo "$@: not recorded under make -n, -t or -q"; exit 0; fi;

zone-test:
	@test -n "$(ZONE)" || { echo "zone-test: set CODETEAM_ZONE"; exit 2; }
	@$(zone_skip_no_exec) cd $(ZONE_ROOT) && $(ZONE_TOOL) test $(ZONE_TEST_FLAGS) -- sh -c '$(ZONE_TEST)'

# One package or a filter, through the same record and lock: a repeat on unchanged
# code answers from its record. make zone-test-one DIR=<pkg> [SWIFT_TEST_ARGS=...] [CARGO_TEST_ARGS=...]
ZONE_TEST_ONE_FLAGS ?= --cached --single --timeout 5400
zone-test-one:
	@test -n "$(DIR)" || { echo "zone-test-one: set DIR"; exit 2; }
	@$(zone_skip_no_exec) cd $(ZONE_ROOT) && $(ZONE_TOOL) test --key "one $(DIR) $(SWIFT_TEST_ARGS) $(CARGO_TEST_ARGS)" $(ZONE_TEST_ONE_FLAGS) -- $(MAKE) --no-print-directory test-one DIR=$(DIR)

zone-test-status:
	@cd $(ZONE_ROOT) && $(ZONE_TOOL) test-status

# warm: make a new worktree ready to work in, mechanically: copy the Rust build folder and
# graft from WARM_FROM, then warm-build. WARM_BUILD=0 copies only.
# warm-build: compile the zone's tests without running them, Rust through sccache and Swift
# through Xcode's compile cache (MOOT_SWIFT_XCODE=1). Code compiled anywhere on this Mac
# before is not compiled again; the lead then rebuilds only what it changes. codeteam also
# runs it in the exchange worktree after a zone's push lands, so exchange's cargo-target
# and the compile cache hold the newest exchange code (BUILD-REBUILD 2.3, 2026-10-23).
WARM_BUILD ?= 1
.PHONY: warm-build warm-graft
warm:
	@test -n "$(WARM_FROM)" || { echo "warm: set CODETEAM_SWT or CODETEAM_EXCHANGE"; exit 2; }
	@cd $(ZONE_ROOT) && for d in $(WARM_DIRS); do $(ZONE_TOOL) warm --from $(WARM_FROM) --target $$d; done
	@$(MAKE) --no-print-directory -C $(ZONE_ROOT) warm-graft
	@if [ "$(WARM_BUILD)" = 1 ]; then $(MAKE) --no-print-directory -C $(ZONE_ROOT) warm-build; fi

warm-graft:
	@cd $(ZONE_ROOT); \
	if [ -z "$(ZONE)" ] || [ "$(ZONE)" = "." ]; then $(ZONE_TOOL) warm --from $(WARM_FROM) --target graft; \
	else echo "warm: building the zone graph ($(GRAFT_SCOPE))"; \
	  graft build $(foreach d,$(GRAFT_SCOPE),--only-dir $(d)) --no-gitignore --no-ignore >/dev/null || exit $$?; fi

warm-build:
	@if [ -z "$(ZONE)" ] || [ "$(ZONE)" = "." ]; then echo "warm-build: no zone (CODETEAM_ZONE)"; exit 0; fi
	@cd $(ZONE_ROOT); \
	if [ -f "$(ZONE)/rust/Cargo.toml" ]; then echo "warm: compiling $(ZONE)/rust tests"; \
	  $(MAKE) --no-print-directory test-one DIR=$(ZONE)/rust CARGO_TEST_ARGS=--no-run || exit $$?; fi; \
	if [ -f "$(ZONE)/Package.swift" ]; then echo "warm: compiling $(ZONE) Swift tests"; \
	  if [ "$$MOOT_SWIFT_XCODE" = 1 ]; then \
	    helper=scripts/moot-test-xcode.py; [ -f $$helper ] || helper="$(CODETEAM_HOME)/bin/swift-test-xcode"; \
	    [ -f "$$helper" ] || { echo "warm: FAILED: MOOT_SWIFT_XCODE=1 but neither scripts/moot-test-xcode.py nor codeteam's swift-test-xcode is here; not running swift build (it would build into $(ZONE)/.build)" >&2; exit 2; }; \
	    python3 "$$helper" "$(ZONE)" --build-only || exit $$?; \
	  else (cd "$(ZONE)" && swift build --build-tests) || exit $$?; fi; fi

endif
