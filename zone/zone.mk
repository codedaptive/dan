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

.PHONY: zone-test zone-test-status warm

zone-test:
	@test -n "$(ZONE)" || { echo "zone-test: set CODETEAM_ZONE"; exit 2; }
	@cd $(ZONE_ROOT) && $(ZONE_TOOL) test -- sh -c '$(ZONE_TEST)'

zone-test-status:
	@cd $(ZONE_ROOT) && $(ZONE_TOOL) test-status

warm:
	@test -n "$(WARM_FROM)" || { echo "warm: set CODETEAM_SWT or CODETEAM_EXCHANGE"; exit 2; }
	@cd $(ZONE_ROOT) && for d in $(WARM_DIRS); do $(ZONE_TOOL) warm --from $(WARM_FROM) --target $$d; done

endif
