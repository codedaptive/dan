ifndef ZONE_MK_LOADED
ZONE_MK_LOADED := 1
ZONE_MK_DIR := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))
ZONE_ENV_TOOL ?= $(abspath $(ZONE_MK_DIR)../bin/zone-tool)
ZONE_ENV_NAMES = $(eval ZONE_ENV_NAMES := $(or $(shell "$(ZONE_ENV_TOOL)" env-names \
	CODETEAM_HOME CODETEAM_ZONE CODETEAM_EXCHANGE CODETEAM_SWT CODETEAM_OWNS CODETEAM_KINDS_BY_NAME \
	CODETEAM_RIT_SELECTOR CODETEAM_TEST_GROUP CODETEAM_MANIFEST CODETEAM_CLEAN_NO_WAIT),$(error $(ZONE_ENV_TOOL) env-names printed no names)))$(ZONE_ENV_NAMES)
zone_env_name = $(patsubst $(1)=%,%,$(filter $(1)=%,$(ZONE_ENV_NAMES)))
zone_env = $($(call zone_env_name,$(1)))
ZONE        ?= $(call zone_env,CODETEAM_ZONE)
ZONE_ROOT   := $(shell git rev-parse --show-toplevel 2>/dev/null || pwd)
ZONE_TOOL   ?= $(call zone_env,CODETEAM_HOME)/bin/zone-tool
ZONE_TEST   ?= first_rc=0; for d in $(ZONE) $(ZONE)/rust; do \
	out=$$($(MAKE) --no-print-directory -C $(ZONE_ROOT) test-one DIR=$$d ZONE_TEST_EXIT_LINE=1); rc=$$?; \
	$(ZONE_TEST_TAKE_EXIT_LINE); $(ZONE_TEST_PRINT_OUT); \
	if test $$rc -ne 0; then echo "zone-test: $$d exit $$rc"; test $$first_rc -ne 0 || first_rc=$$rc; fi; \
	done; exit $$first_rc
EXCHANGE    ?= $(call zone_env,CODETEAM_EXCHANGE)
WARM_FROM   ?= $(or $(call zone_env,CODETEAM_SWT),$(EXCHANGE),$(ZONE_ROOT))
WARM_DIRS   ?= cargo-target
ZONE_TEST_FLAGS ?=
CLASS ?=
ZONE_JOB_WAIT ?= auto

.PHONY: zone-test zone-test-one zone-test-status zone-check warm

# A recipe line that names $(MAKE) runs even under make -n, -t or -q, so without this
# guard `make -n zone-test-one` would run zone-tool, whose inner make only prints and
# exits 0, and file a PASS record that --cached then replays (GR1, 2026-10-25). Same
# logic as the moot root Makefile's zone_skip_no_exec: it reads MAKEFLAGS as GNU make
# 3.81 writes it, stops at "--" or the first VAR=value, and counts n, t or q only in
# the leading undashed flag word or a single-dash word.
zone_skip_no_exec = skip=; first=1; for w in $$MAKEFLAGS; do case "$$w" in --|*=*) break;; --just-print|--dry-run|--recon|--touch|--question) skip=1;; --*) ;; -*[ntq]*) skip=1;; [!-]*[ntq]*|[ntq]*) test -n "$$first" && skip=1;; esac; first=; done; if test -n "$$skip"; then echo "$@: not recorded under make -n, -t or -q"; exit 0; fi;

ZONE_TEST_KINDS_WORD = $(if $(filter 1,$(strip $(call zone_env,CODETEAM_KINDS_BY_NAME))),env:$(call zone_env_name,CODETEAM_KINDS_BY_NAME)=1)
ZONE_TEST_RIT_WORD = $(if $(strip $(call zone_env,CODETEAM_RIT_SELECTOR)),env:$(call zone_env_name,CODETEAM_RIT_SELECTOR)=$(strip $(call zone_env,CODETEAM_RIT_SELECTOR)))
ZONE_TEST_ENV_WORDS = $(strip $(filter-out $(ZONE_TEST_KINDS_WORD),$(foreach v,$(filter-out $(call zone_env_name,CODETEAM_RIT_SELECTOR),$(ZONE_TEST_KEY_VARS)),$(if $(strip $($(v))),env:$(v)=$(strip $($(v)))))) $(ZONE_TEST_KINDS_WORD) $(ZONE_TEST_RIT_WORD))
ZONE_TEST_SALT = $(if $(ZONE_ROOT_MAKEFILE),$(if $(ZONE_TEST_ENV_WORDS),--salt "$(ZONE_TEST_ENV_WORDS)"),--salt "owns=$(call zone_env,CODETEAM_OWNS)$(if $(ZONE_TEST_ENV_WORDS), $(ZONE_TEST_ENV_WORDS))")

zone-test:
	@test -n "$(ZONE)" || { echo "zone-test: set $(call zone_env_name,CODETEAM_ZONE)"; exit 2; }
	@$(zone_skip_no_exec) cd $(ZONE_ROOT) && $(ZONE_TOOL) job submit --class $(or $(CLASS),full) --wait $(ZONE_JOB_WAIT) $(ZONE_TEST_SALT) $(ZONE_TEST_FLAGS) -- sh -c '$(ZONE_TEST)'

zone_quote = '$(subst ','\'',$(1))'
ZONE_ROOT_MAKEFILE := $(shell cd $(call zone_quote,$(ZONE_ROOT)) 2>/dev/null && for f in GNUmakefile makefile Makefile; do if test -e $$f; then echo $$f; break; fi; done)
ZONE_TEST_DIR_REL = $(patsubst $(ZONE_ROOT)/%,%,$(DIR))
ZONE_TEST_RUN_GROUP = $(or $(strip $(call zone_env,CODETEAM_TEST_GROUP)),$(strip $(GROUP)),unit)
ZONE_TEST_FILE_KIND = $(if $(and $(ZONE_TEST_KINDS_WORD),$(if $(ZONE_ROOT_MAKEFILE),,1),$(filter %.py %.sh,$(ZONE_TEST_DIR_REL)),$(wildcard $(ZONE_ROOT)/$(ZONE_TEST_DIR_REL)),$(if $(wildcard $(ZONE_ROOT)/$(ZONE_TEST_DIR_REL)/.),,1)),$(filter-out $(ZONE_TEST_RUN_GROUP),$(lastword $(filter unit integration validation,$(subst /, ,$(dir $(ZONE_TEST_DIR_REL)))))))
ZONE_TEST_GROUP_KEY = $(if $(ZONE_TEST_FILE_KIND),$(if $(filter-out unit,$(ZONE_TEST_FILE_KIND)), test-group=$(ZONE_TEST_FILE_KIND)),$(if $(filter-out unit,$(GROUP)), group=$(GROUP))$(if $(filter-out unit,$(call zone_env,CODETEAM_TEST_GROUP)), test-group=$(call zone_env,CODETEAM_TEST_GROUP)))
ZONE_TEST_ARGS_KEY = $(if $(strip $(PYTEST_ARGS)), pytest=$(strip $(PYTEST_ARGS)))$(if $(strip $(PYTEST_ADDOPTS)), pytest-addopts=$(strip $(PYTEST_ADDOPTS)))
ZONE_TEST_ONE_KEY = $(if $(ZONE_ROOT_MAKEFILE),one $(DIR) $(SWIFT_TEST_ARGS) $(CARGO_TEST_ARGS),$(strip one $(DIR) $(SWIFT_TEST_ARGS) $(CARGO_TEST_ARGS) owns=$(call zone_env,CODETEAM_OWNS)))$(ZONE_TEST_ARGS_KEY)$(ZONE_TEST_GROUP_KEY)$(ZONE_TEST_CMD_KEY)$(if $(ZONE_TEST_ENV_WORDS), $(ZONE_TEST_ENV_WORDS))
ZONE_TEST_ONE_FLAGS ?= --cached --single
ZONE_TEST_ONE_DEFAULT_CMD = $(MAKE) --no-print-directory test-one DIR=$(DIR)
ZONE_TEST_ONE_CMD ?= $(ZONE_TEST_ONE_DEFAULT_CMD)
define zone_nl


endef
$(eval define ZONE_TEST_ONE_TEAM_CMD$(zone_nl)$(value ZONE_TEST_ONE_CMD)$(zone_nl)endef)
zone_jin_result = $(if $(filter failed,$(firstword $(1))),$(error zone-tool jin-team $(1)),$(1))
ZONE_JIN_TEAM = $(eval ZONE_JIN_TEAM := $(if $(call zone_env,CODETEAM_MANIFEST),$(call zone_jin_result,$(shell \
	MAKEFLAGS='$(subst ','\'',$(MAKEFLAGS))'; { $(zone_skip_no_exec) } >/dev/null; \
	grep -qs 'jin[.]toml' "$(patsubst ~/%,$(HOME)/%,$(call zone_env,CODETEAM_MANIFEST))" || exit 0; \
	out=$$($(call zone_env_name,CODETEAM_MANIFEST)="$(call zone_env,CODETEAM_MANIFEST)" $(ZONE_TOOL) jin-team); rc=$$?; \
	if test "$$rc" = 0 && test "$$out" = jin-team; then echo jin-team; \
	elif test "$$rc" != 1; then printf 'failed with exit %s: %s\n' "$$rc" "$$out"; fi))))$(ZONE_JIN_TEAM)
override ZONE_TEST_ONE_CMD = $(if $(filter jin-team,$(ZONE_JIN_TEAM)),$(ZONE_TOOL) test-one $(DIR),$(ZONE_TEST_ONE_TEAM_CMD))
unexport ZONE_TEST_ONE_CMD
ZONE_TEST_CMD_KEY = $(if $(and $(findstring $(ZONE_TEST_ONE_DEFAULT_CMD),$(ZONE_TEST_ONE_CMD)),$(findstring $(ZONE_TEST_ONE_CMD),$(ZONE_TEST_ONE_DEFAULT_CMD))),, cmd=$(shell printf '%s' '$(ZONE_TEST_ONE_CMD)' | shasum -a 256 | cut -c1-12))
ZONE_TEST_SUBMIT_ENV = $(if $(strip $(ZONE_TEST_KEY_VARS)),ZONE_TEST_KEY_VARS='$(strip $(ZONE_TEST_KEY_VARS))' $(foreach v,$(ZONE_TEST_KEY_VARS),$(if \
	$(or $(findstring ',$($(v))),$(findstring $$,$($(v)))),,$(if $(strip $($(v))),$(v)='$(strip $($(v)))' ))))
ZONE_TEST_CRATE_MAKE = ZONE_TEST_ONE_CMD=$(call zone_quote,$(value ZONE_TEST_ONE_TEAM_CMD)) $(MAKE) --no-print-directory \
	$(if $(ZONE_ROOT_MAKEFILE),-f $(ZONE_ROOT_MAKEFILE) )-f $(call zone_quote,$(ZONE_MK_DIR)zone.mk) zone-test-one ZONE_TEST_ONE_NO_FANOUT=1 ZONE_TEST_EXIT_LINE=1
ZONE_TEST_FANS_OUT = $(if $(strip $(ZONE_TEST_ONE_NO_FANOUT) $(SWIFT_TEST_ARGS) $(CARGO_TEST_ARGS) $(PYTEST_ARGS)),,1)
ZONE_TEST_SUBMIT = $(if $(ZONE_TEST_FILE_KIND),$(call zone_env_name,CODETEAM_TEST_GROUP)=$(ZONE_TEST_FILE_KIND) )$(ZONE_TEST_SUBMIT_ENV)$(ZONE_TOOL) job submit --class $(or $(CLASS),dev) --wait $(ZONE_JOB_WAIT) --key '$(subst ','\'',$(ZONE_TEST_ONE_KEY))' --scope "$(DIR)" $(ZONE_TEST_ONE_FLAGS) -- sh -c '$(ZONE_TEST_ONE_CMD)'
ZONE_TEST_SUBMIT_CAPTURED = out=$$( $(ZONE_TEST_SUBMIT) )
ZONE_TEST_WAITING_TICKET = $$(printf '%s\n' "$$out" | sed -n '$$s/^WAITING: zone-tool job wait //p')
ZONE_TEST_PRINT_OUT = { test -z "$$out" || printf "%s\n" "$$out"; }
ZONE_TEST_ADD_ITEM = test $$rc -eq 0 || items="$$items $${ticket:-$$rc}"
ZONE_TEST_PRINT_EXIT_LINE = $(if $(filter 1,$(ZONE_TEST_EXIT_LINE)),echo "zone-test-exit $$rc";)
ZONE_TEST_TAKE_EXIT_LINE = settled=$$(printf "%s\n" "$$out" | sed -n "\$$s/^zone-test-exit \([0-9][0-9]*\)\$$/\1/p"); \
	if test -n "$$settled"; then rc=$$settled; out=$$(printf "%s\n" "$$out" | sed "\$$d"); fi
ZONE_TEST_FANOUT = items=; ticket=; test $$rc -ne 4 || ticket=$(ZONE_TEST_WAITING_TICKET); \
	if test -n "$$ticket"; then printf '%s\n' "$$out" | sed '/^WAITING: /d'; else $(ZONE_TEST_PRINT_OUT); fi; $(ZONE_TEST_ADD_ITEM); \
	crates=$$($(ZONE_TOOL) kit-crates $(call zone_quote,$(ZONE_TEST_DIR_REL))); rc=$$?; ticket=; $(ZONE_TEST_ADD_ITEM); \
	for crate in $$crates; do \
		out=$$($(ZONE_TEST_CRATE_MAKE) ZONE_JOB_WAIT=1 DIR="$$crate"); rc=$$?; $(ZONE_TEST_TAKE_EXIT_LINE); \
		ticket=; test $$rc -ne 4 || ticket=$(ZONE_TEST_WAITING_TICKET); \
		test -n "$$ticket" || $(ZONE_TEST_PRINT_OUT); $(ZONE_TEST_ADD_ITEM); done; \
	rc=0; test -z "$$items" || $(ZONE_TOOL) job wait-all --since $$start --max $(ZONE_JOB_WAIT) $$items || rc=$$?;
zone-test-one:
	@test -n "$(DIR)" || { echo "zone-test-one: set DIR"; exit 2; }
	@test $(words $(DIR)) -eq 1 || { echo 'zone-test-one: DIR takes one path; got: $(subst ','\'',$(DIR))' >&2; exit 2; }
	@$(if $(and $(ZONE_TEST_FILE_KIND),$(filter command line,$(origin $(call zone_env_name,CODETEAM_TEST_GROUP)))),echo 'zone-test-one: a $(call zone_env_name,CODETEAM_TEST_GROUP) on the command line would override the file'\''s kind in the job; run $(call zone_env_name,CODETEAM_TEST_GROUP)=$(ZONE_TEST_FILE_KIND) make zone-test-one DIR=$(subst ','\'',$(DIR))' >&2; exit 2,:)
	@$(zone_skip_no_exec) $(if $(ZONE_TEST_FANS_OUT),start=$$(date +%s); )cd $(ZONE_ROOT) && $(if $(ZONE_TEST_FANS_OUT),$(ZONE_TEST_SUBMIT_CAPTURED),$(ZONE_TEST_SUBMIT)); rc=$$?; $(if $(ZONE_TEST_FANS_OUT),$(ZONE_TEST_FANOUT),$(ZONE_TEST_PRINT_EXIT_LINE)) exit $$rc

zone-check:
	@cd $(ZONE_ROOT) && ZONE_CHECK_TARGET='$(if $(filter command line,$(origin TARGET)),$(subst ','\'',$(TARGET)))' $(ZONE_TOOL) check $(if $(filter command line,$(origin GROUP) $(origin TARGET)),,--all-groups )$(DIR)

zone-test-status:
	@cd $(ZONE_ROOT) && $(ZONE_TOOL) test-status

ifeq ($(ZONE_ROOT_MAKEFILE),)
.PHONY: test-one
test-one:
	@test -n "$(DIR)" || { echo "test-one: set DIR"; exit 2; }
	@cd $(ZONE_ROOT) && $(ZONE_TOOL) test-one "$(DIR)"; rc=$$?; $(ZONE_TEST_PRINT_EXIT_LINE) exit $$rc
endif

WARM_BUILD ?= 1
.PHONY: warm-build zone-clean

CLEAN_DIRS ?= cargo-target target .build DerivedData
zone-clean:
	@$(ZONE_TOOL) clean $(if $(filter 1,$(call zone_env,CODETEAM_CLEAN_NO_WAIT)),--no-wait )"$(ZONE_ROOT)"
zone_hash := \#
ZONE_ROOT_RULES := $(shell { $(MAKE) -C $(call zone_quote,$(ZONE_ROOT)) -pnq ZONE_MK_LOADED=1 $(call zone_quote,MAKECMDGOALS=$(subst $$,$$$$,$(MAKECMDGOALS))) . 2>/dev/null; echo "zone-query-exit $$?"; } | awk '/^zone-query-exit [01]$$/{answered=1} /^$(zone_hash) Files$$/{files=1} /^$(zone_hash) Not a target:/{skip=1;next} /^(clean|tingclean)::?([^=]|$$)/ && files && !skip {split($$0,rule,":");found[rule[1]]=1} {skip=0} END{if(!answered || !files)print "failed failed"; else print (("clean" in found)?"repo":"absent"), (("tingclean" in found)?"repo":"absent")}')
ZONE_ROOT_CLEAN := $(word 1,$(ZONE_ROOT_RULES))
ZONE_ROOT_TINGCLEAN := $(word 2,$(ZONE_ROOT_RULES))
ifeq ($(ZONE_ROOT_CLEAN),absent)
.PHONY: clean
clean: zone-clean
else ifneq ($(ZONE_ROOT_CLEAN),repo)
$(warning warning: the clean query failed in $(ZONE_ROOT); zone-clean is not added to clean and tingclean is not added)
endif
ifeq ($(ZONE_ROOT_TINGCLEAN),absent)
.PHONY: tingclean
tingclean:
	@$(ZONE_TOOL) tingclean "$(ZONE_ROOT)"
endif
warm:
	@cd $(ZONE_ROOT) && for d in $(WARM_DIRS); do $(ZONE_TOOL) warm --from $(WARM_FROM) --target $$d; done
	@if [ "$(WARM_BUILD)" = 1 ] && [ -n "$(ZONE)" ] && [ "$(ZONE)" != "." ]; then $(MAKE) --no-print-directory -C $(ZONE_ROOT) warm-build; fi

warm-build:
	@if [ -z "$(ZONE)" ] || [ "$(ZONE)" = "." ]; then echo "warm-build: no zone ($(call zone_env_name,CODETEAM_ZONE))"; exit 0; fi
	@cd $(ZONE_ROOT); \
	if [ -f "$(ZONE)/rust/Cargo.toml" ]; then echo "warm: compiling $(ZONE)/rust tests"; \
	  $(MAKE) --no-print-directory test-one DIR=$(ZONE)/rust CARGO_TEST_ARGS=--no-run || exit $$?; fi; \
	if [ -f "$(ZONE)/Package.swift" ]; then echo "warm: compiling $(ZONE) Swift tests"; \
	  if [ "$$MOOT_SWIFT_XCODE" = 1 ]; then \
	    helper=scripts/moot-test-xcode.py; [ -f $$helper ] || helper="$(call zone_env,CODETEAM_HOME)/bin/swift-test-xcode"; \
	    [ -f "$$helper" ] || { echo "warm: FAILED: MOOT_SWIFT_XCODE=1 but neither scripts/moot-test-xcode.py nor ccdan's swift-test-xcode is here; not running swift build (it would build into $(ZONE)/.build)" >&2; exit 2; }; \
	    python3 "$$helper" "$(ZONE)" --build-only || exit $$?; \
	  else (cd "$(ZONE)" && swift build --build-tests) || exit $$?; fi; fi

endif
