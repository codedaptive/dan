# Include from a zone's Makefile:   include $(CODETEAM)/zone/zone.mk
# The zone sets TEST_CMD (its own test command) and EXCHANGE (the exchange worktree path).
ZONE_TOOL ?= zone-tool
TEST_CMD  ?= $(error set TEST_CMD to the zone's test command)
EXCHANGE  ?= $(error set EXCHANGE to the exchange worktree path)
WARM_DIR  ?= target

.PHONY: test test-status warm

test:
	@$(ZONE_TOOL) test -- $(TEST_CMD)

test-status:
	@$(ZONE_TOOL) test-status

warm:
	@$(ZONE_TOOL) warm --from $(EXCHANGE) --target $(WARM_DIR)
