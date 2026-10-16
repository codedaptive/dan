# Zone targets for a monorepo. Include from the repo Makefile:
#   -include $(CODETEAM_HOME)/zone/zone.mk
# codeteam's launch script sets CODETEAM_HOME and CODETEAM_ZONE (the zone's path in the repo).
# ZONE_TEST runs the zone's tests; the default runs the Swift package and the Rust crate.
ZONE        ?= $(CODETEAM_ZONE)
ZONE_TOOL   ?= $(CODETEAM_HOME)/bin/zone-tool
ZONE_TEST   ?= $(MAKE) --no-print-directory test-one DIR=$(ZONE) && $(MAKE) --no-print-directory test-one DIR=$(ZONE)/rust
EXCHANGE    ?= $(CODETEAM_EXCHANGE)
WARM_DIRS   ?= cargo-target $(ZONE)/.build

.PHONY: zone-test zone-test-status warm

zone-test:
	@test -n "$(ZONE)" || { echo "zone-test: set CODETEAM_ZONE"; exit 2; }
	@$(ZONE_TOOL) test -- sh -c '$(ZONE_TEST)'

zone-test-status:
	@$(ZONE_TOOL) test-status

warm:
	@test -n "$(EXCHANGE)" || { echo "warm: set CODETEAM_EXCHANGE"; exit 2; }
	@for d in $(WARM_DIRS); do $(ZONE_TOOL) warm --from $(EXCHANGE) --target $$d; done
