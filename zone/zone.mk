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
WARM_DIRS   ?= cargo-target $(ZONE)/.build graft
# zone-test options (zone-tool test --help): empty runs as before. Planned default:
# --cached --single --timeout 5400. Override one run with `make zone-test ZONE_TEST_FLAGS=`.
ZONE_TEST_FLAGS ?=

.PHONY: zone-test zone-test-one zone-test-status warm

zone-test:
	@test -n "$(ZONE)" || { echo "zone-test: set CODETEAM_ZONE"; exit 2; }
	@cd $(ZONE_ROOT) && $(ZONE_TOOL) test $(ZONE_TEST_FLAGS) -- sh -c '$(ZONE_TEST)'

# One package or a filter, through the same record and lock: a repeat on unchanged
# code answers from its record. make zone-test-one DIR=<pkg> [SWIFT_TEST_ARGS=...] [CARGO_TEST_ARGS=...]
ZONE_TEST_ONE_FLAGS ?= --cached --single --timeout 5400
zone-test-one:
	@test -n "$(DIR)" || { echo "zone-test-one: set DIR"; exit 2; }
	@cd $(ZONE_ROOT) && $(ZONE_TOOL) test --key "one $(DIR) $(SWIFT_TEST_ARGS) $(CARGO_TEST_ARGS)" $(ZONE_TEST_ONE_FLAGS) -- $(MAKE) --no-print-directory test-one DIR=$(DIR)

zone-test-status:
	@cd $(ZONE_ROOT) && $(ZONE_TOOL) test-status

warm:
	@test -n "$(WARM_FROM)" || { echo "warm: set CODETEAM_SWT or CODETEAM_EXCHANGE"; exit 2; }
	@cd $(ZONE_ROOT) && for d in $(WARM_DIRS); do $(ZONE_TOOL) warm --from $(WARM_FROM) --target $$d; done

endif
