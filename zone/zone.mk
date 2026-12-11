# Zone targets for a monorepo. codeteam's launch script exports
# MAKEFILES=<codeteam>/zone/zone.mk, so make reads this file in every worktree.
# A repo Makefile may also include it: -include $(CODETEAM_HOME)/zone/zone.mk
# The launch script sets CODETEAM_HOME and CODETEAM_ZONE (the zone's path in the repo).
# CODETEAM_HOME must be an absolute path (launchers set it from the machine's home): a ~ is not expanded where it is quoted, as in warm-build's swift-test-xcode path.
# One file over 150 lines: the launch script's MAKEFILES names this single file, which every team's worktrees read;
# its targets share the variables set at the top.
ifndef ZONE_MK_LOADED
ZONE_MK_LOADED := 1
# ZONE_TEST runs the zone's tests: the repo's test-one on $(ZONE), then on $(ZONE)/rust.
# A repo with its own Makefile decides what test-one runs there. In a repo with none,
# zone.mk's test-one below runs, and the $(ZONE)/rust leg usually finds no folder and
# prints "no tests".
ZONE        ?= $(CODETEAM_ZONE)
# Every target runs from the worktree root, so it works from any folder in it.
ZONE_ROOT   := $(shell git rev-parse --show-toplevel 2>/dev/null || pwd)
ZONE_TOOL   ?= $(CODETEAM_HOME)/bin/zone-tool
ZONE_TEST   ?= $(MAKE) --no-print-directory -C $(ZONE_ROOT) test-one DIR=$(ZONE) && $(MAKE) --no-print-directory -C $(ZONE_ROOT) test-one DIR=$(ZONE)/rust
EXCHANGE    ?= $(CODETEAM_EXCHANGE)
# With neither (an orchestrator's or a staff session's work order tree), the tree itself: zone-tool warm keeps a
# build already there (codeteam-land's wo-cut clones one in) and otherwise clones the freshest sibling tree's
# (Orc-Tessera #3953, 2026-11-12: warm refused in an orc work order tree).
WARM_FROM   ?= $(or $(CODETEAM_SWT),$(EXCHANGE),$(ZONE_ROOT))
# Copied in by warm (APFS copy-on-write: near-instant, no extra disk until a file changes).
# A Rust build folder stays valid when copied; a Swift one does not (SwiftPM ties a build
# to its folder), so Swift is warmed by building through Xcode's compile cache instead
# (BUILD-REBUILD 2.2/2.3, 2026-10-23).
WARM_DIRS   ?= cargo-target
# The code index (CodeGraph) follows each worktree by itself: no warm step (graft retired 2026-10-29).
# zone-test options (zone-tool test --help): empty runs as before. Override one run with
# `make zone-test ZONE_TEST_FLAGS=...`.
ZONE_TEST_FLAGS ?=
# Both targets submit their run to the build queue (zone-tool job submit): the runner starts it when its
# class has a share free and the machine is not busy. CLASS picks the class (full, post, pre, dev); each
# target has its own default, below. ZONE_JOB_WAIT is how long make waits for the result, in seconds; a
# job still waiting then makes the recipe fail with zone-tool's exit 4 (make reports "Error 4") and print the
# `zone-tool job wait <ticket>` that continues the wait. The wait must end before the caller's shell kills
# make, so `auto` (the default) takes the shell limit from BASH_DEFAULT_TIMEOUT_MS (codeteam sessions set it
# to 30 minutes) less a minute, and 100 s when it is unset (Claude Code's own limit is 120 s). A number of
# seconds sets it; 0 waits until the job is done (gates and scripts).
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

# In a repo with no Makefile, a zone of `.` runs the lane's CODETEAM_OWNS (test-one below),
# so the same code can need a different answer when only CODETEAM_OWNS changes. The suite
# record keeps its one name (.test-record.json) and its hash stays the code's alone (push-up's
# covered check and test-status compare it in sessions without CODETEAM_OWNS; on a ccjin team they read ccjin), so OWNS goes
# in as a salt: a record answers --cached or --single only for the same OWNS. A repo with its
# own Makefile gets no salt and its zone-tool arguments are as they were.
# Opt-in variables (Orc-Moot #3989, D353): an environment variable that turns tests on (moot's
# MOOT_LIVE_PALACE_PUMP=1 runs its live pump twin, which skips without it) changes what a run proves but not its
# command, so a record of the run with it off would answer the run with it on. A product names such variables in
# ZONE_TEST_KEY_VARS (its own Makefile, after zone.mk is read, or the manifest's [env]); each one set and non-empty,
# on make's command line or in the environment, adds the word env:NAME=value to zone-test-one's key and to
# zone-test's salt. Names unset or empty add nothing, so every other record keeps its key byte for byte. A value is
# one word with no quotes or $.
# CODETEAM_KINDS_BY_NAME=1 (exactly 1 after strip, on make's command line or in the environment) makes zone-tool
# test-one select its group's tests by name (Bob's V55-25 item 1), so it adds env:CODETEAM_KINDS_BY_NAME=1 after
# the ZONE_TEST_KEY_VARS words whether or not it is listed there, once. Any other value adds nothing of its own.
# CODETEAM_RIT_SELECTOR, which a calling zone's RIT step exports (D525) and zone-tool test-one passes to the tests,
# narrows a run to the RITs wherever the tests read it, so whenever it is set and non-empty it adds
# env:CODETEAM_RIT_SELECTOR=<value> last, listed in ZONE_TEST_KEY_VARS or not, once: a RIT-only record never
# answers a whole run, nor a whole one a RIT-only run.
ZONE_TEST_KINDS_WORD = $(if $(filter 1,$(strip $(CODETEAM_KINDS_BY_NAME))),env:CODETEAM_KINDS_BY_NAME=1)
ZONE_TEST_RIT_WORD = $(if $(strip $(CODETEAM_RIT_SELECTOR)),env:CODETEAM_RIT_SELECTOR=$(strip $(CODETEAM_RIT_SELECTOR)))
ZONE_TEST_ENV_WORDS = $(strip $(filter-out $(ZONE_TEST_KINDS_WORD),$(foreach v,$(filter-out CODETEAM_RIT_SELECTOR,$(ZONE_TEST_KEY_VARS)),$(if $(strip $($(v))),env:$(v)=$(strip $($(v)))))) $(ZONE_TEST_KINDS_WORD) $(ZONE_TEST_RIT_WORD))
ZONE_TEST_SALT = $(if $(ZONE_ROOT_MAKEFILE),$(if $(ZONE_TEST_ENV_WORDS),--salt "$(ZONE_TEST_ENV_WORDS)"),--salt "owns=$(CODETEAM_OWNS)$(if $(ZONE_TEST_ENV_WORDS), $(ZONE_TEST_ENV_WORDS))")

zone-test:
	@test -n "$(ZONE)" || { echo "zone-test: set CODETEAM_ZONE"; exit 2; }
	@$(zone_skip_no_exec) cd $(ZONE_ROOT) && $(ZONE_TOOL) job submit --class $(or $(CLASS),full) --wait $(ZONE_JOB_WAIT) $(ZONE_TEST_SALT) $(ZONE_TEST_FLAGS) -- sh -c '$(ZONE_TEST)'

# One package or a filter, through the same record and lock: a repeat of the same command on
# unchanged code answers from its record (a changed ZONE_TEST_ONE_CMD runs; D386; on a ccjin team receipts answer, INTERFACE.md). make zone-test-one DIR=<pkg> [SWIFT_TEST_ARGS=...] [CARGO_TEST_ARGS=...] [PYTEST_ARGS=...] [CLASS=...]
# Class dev by default (the first class to hold back when the machine is busy); CLASS=pre or CLASS=post
# queues the run in that class instead.
# --scope: the record stands until something DIR's tests can touch changes (Bob, 2026-11-01).
# The default ZONE_TEST_ONE_CMD runs the repo's test-one: the repo Makefile's, or zone.mk's own (below)
# in a repo with none; a team may set ZONE_TEST_ONE_CMD instead. A DIR of placeholder files only, outside any
# package, runs neither: zone-tool test records NO TESTS (placeholder_only).
# SWIFT_TEST_ARGS, CARGO_TEST_ARGS and PYTEST_ARGS reach a repo Makefile's test-one (moot's
# moot-test reads PYTEST_ARGS), and all three key the record (on a ccjin team no record is kept, and a zone-tool test they narrow runs the given command as one ccjin command check). Of the three, zone.mk's own test-one narrows
# its run by PYTEST_ARGS only, in zone-tool test-one's environment: words naming pytest files make the run those files
# only, one pytest process per folder's files as planned files run (INTERFACE.md), and a named file of another
# group than the run's is refused (exit 2); otherwise its words join each pytest command before the test paths, and with
# them DIR's scripts and .sh files do not run (a filter names pytest tests). Exported PYTEST_ADDOPTS reaches zone.mk's
# pytest as command-line options, not the scripts' environment; a repo Makefile controls whether it reaches pytest there. Keying it distinguishes
# narrowed runs subject to the collision limits below.
# The repo's own makefile, if it has one: empty means zone.mk supplies test-one (below).
ZONE_ROOT_MAKEFILE := $(wildcard $(ZONE_ROOT)/GNUmakefile $(ZONE_ROOT)/makefile $(ZONE_ROOT)/Makefile)
# In a repo with no makefile, zone.mk's test-one runs the paths in CODETEAM_OWNS when DIR is
# the repo root, so the same DIR on unchanged code runs different tests under a different
# OWNS: the key carries owns=, else a record made under one OWNS (or a refusal under none)
# answers for another. It is added for every DIR, which spares make from recognising the
# spellings of the root (., ./, an absolute path). A repo with its own makefile keeps the
# key without it, byte for byte, so the records it already has still match; the other branch
# is new, so it is stripped to single spaces ("one pkg owns=a:b").
# D281 groups (unit, integration, validation): a repo Makefile's test-one reads GROUP (default unit).
# zone.mk's own test-one runs zone-tool test-one, which gives the tests CODETEAM_TEST_GROUP set to the run's group
# (CODETEAM_TEST_GROUP, else GROUP, else unit); the tests' gates read that name, and a command-line GROUP also reaches
# them in the environment. The tests decide what to run; with CODETEAM_KINDS_BY_NAME=1 zone-tool test-one also runs
# only the tests named the group (an unnamed test runs only in the unit run, unless its own markers keep it out of
# one). Without it, a DIR=. run still skips an owned path named another group and ignores another group's folders below an owned folder. Keep their key terms separate. Non-unit values go in the key so a unit record never answers for an
# integration run; unset or unit keeps the existing key so no record is invalidated.
# With CODETEAM_KINDS_BY_NAME=1, zone.mk's own test-one and a DIR that is an existing .py or .sh file (not a folder)
# whose folder kind (the deepest folder of its parent named unit, integration or validation, as
# share/codeteam_folder_kind.py reads it) is another group than the run's, the run is the one
# `CODETEAM_TEST_GROUP=<kind> make zone-test-one DIR=<file>` makes: the job gets CODETEAM_TEST_GROUP=<kind> and the
# key's group words are test-group=<kind> alone (none for unit; a GROUP's group= word is left out). zone-tool test-one's group then decides the rest, so the file runs as its kind
# instead of running no tests. A script (a .sh, or a .py not named test_*.py or *_test.py) directly in a tests/<kind>
# folder is kinded the same way: zone-tool's _test_one_plan runs it whatever the group, and the kind sets the group its
# gates read. An absolute DIR under ZONE_ROOT is read relative to it. A
# CODETEAM_TEST_GROUP given on make's command line would reach the job's nested make through MAKEFLAGS and win there,
# so such a run is refused (exit 2, nothing submitted) with the environment spelling to use instead.
ZONE_TEST_DIR_REL = $(patsubst $(ZONE_ROOT)/%,%,$(DIR))
ZONE_TEST_RUN_GROUP = $(or $(strip $(CODETEAM_TEST_GROUP)),$(strip $(GROUP)),unit)
ZONE_TEST_FILE_KIND = $(if $(and $(ZONE_TEST_KINDS_WORD),$(if $(ZONE_ROOT_MAKEFILE),,1),$(filter %.py %.sh,$(ZONE_TEST_DIR_REL)),$(wildcard $(ZONE_ROOT)/$(ZONE_TEST_DIR_REL)),$(if $(wildcard $(ZONE_ROOT)/$(ZONE_TEST_DIR_REL)/.),,1)),$(filter-out $(ZONE_TEST_RUN_GROUP),$(lastword $(filter unit integration validation,$(subst /, ,$(dir $(ZONE_TEST_DIR_REL)))))))
ZONE_TEST_GROUP_KEY = $(if $(ZONE_TEST_FILE_KIND),$(if $(filter-out unit,$(ZONE_TEST_FILE_KIND)), test-group=$(ZONE_TEST_FILE_KIND)),$(if $(filter-out unit,$(GROUP)), group=$(GROUP))$(if $(filter-out unit,$(CODETEAM_TEST_GROUP)), test-group=$(CODETEAM_TEST_GROUP)))
# Unset, empty or whitespace-only values add nothing, keeping the key byte for byte. Labels distinguish pytest terms
# from the unlabelled SWIFT/CARGO terms. Accepted limits: a value containing a label word can
# still collide, and zone-tool job submit collapses whitespace in --key, so values differing
# only in inner whitespace share a record.
ZONE_TEST_ARGS_KEY = $(if $(strip $(PYTEST_ARGS)), pytest=$(strip $(PYTEST_ARGS)))$(if $(strip $(PYTEST_ADDOPTS)), pytest-addopts=$(strip $(PYTEST_ADDOPTS)))
ZONE_TEST_ONE_KEY = $(if $(ZONE_ROOT_MAKEFILE),one $(DIR) $(SWIFT_TEST_ARGS) $(CARGO_TEST_ARGS),$(strip one $(DIR) $(SWIFT_TEST_ARGS) $(CARGO_TEST_ARGS) owns=$(CODETEAM_OWNS)))$(ZONE_TEST_ARGS_KEY)$(ZONE_TEST_GROUP_KEY)$(ZONE_TEST_CMD_KEY)$(if $(ZONE_TEST_ENV_WORDS), $(ZONE_TEST_ENV_WORDS))
ZONE_TEST_ONE_FLAGS ?= --cached --single
# The command that tests one DIR: the repo's own `make test-one` by default. A team whose repo has no test-one (a Makefile without one, or a different way to test) sets
# ZONE_TEST_ONE_CMD in its manifest's [env] (e.g. fulcrum: codeteam's swift-test-xcode on the package), so the
# zone-test-one target, its record and its cache work the same everywhere (2026-10-31).
ZONE_TEST_ONE_DEFAULT_CMD = $(MAKE) --no-print-directory test-one DIR=$(DIR)
ZONE_TEST_ONE_CMD ?= $(ZONE_TEST_ONE_DEFAULT_CMD)
# Another command than the default keys its own record, log and lock: one word, cmd=<12 hex of the command's sha256>,
# so its spaces and quotes add no filter words. Exact equality (two findstrings), since filter-out compares word by word
# and would take `$(MAKE) test-one DIR=$(DIR)` (the default `$(MAKE) --no-print-directory test-one DIR=$(DIR)` less
# a word) for the default; the default adds nothing, keeping the key byte for byte.
# Recursive, so only the key pays the shell call. The command holds no single quote (the recipe wraps it in sh -c '...').
ZONE_TEST_CMD_KEY = $(if $(and $(findstring $(ZONE_TEST_ONE_DEFAULT_CMD),$(ZONE_TEST_ONE_CMD)),$(findstring $(ZONE_TEST_ONE_CMD),$(ZONE_TEST_ONE_DEFAULT_CMD))),, cmd=$(shell printf '%s' '$(ZONE_TEST_ONE_CMD)' | shasum -a 256 | cut -c1-12))
# Single-quote the key, escaping embedded quotes: quotes, backticks and $(...) in values
# must reach zone-tool literally rather than be interpreted by the shell.
# DIR is one path: zone-tool test-one and --scope take one, so a DIR of more than one word is refused (exit 2) before
# anything is submitted. zone-tool test-one itself refuses a DIR holding a comma that is not an existing path (exit 2,
# which zone-tool test records as FAIL).
# On a ccjin team zone-tool's exit 8 (no check at this level) ends its output with `zone-test: SKIPPED (no check at
# this level)`, printed by zone-tool, not by this recipe, for a reader of make's output: make reports Error 8 and
# exits 2. An exit 8 on a team that is not ccjin prints no such line.
zone-test-one:
	@test -n "$(DIR)" || { echo "zone-test-one: set DIR"; exit 2; }
	@test $(words $(DIR)) -eq 1 || { echo 'zone-test-one: DIR takes one path; got: $(subst ','\'',$(DIR))' >&2; exit 2; }
	@$(if $(and $(ZONE_TEST_FILE_KIND),$(filter command line,$(origin CODETEAM_TEST_GROUP))),echo 'zone-test-one: a CODETEAM_TEST_GROUP on the command line would override the file'\''s kind in the job; run CODETEAM_TEST_GROUP=$(ZONE_TEST_FILE_KIND) make zone-test-one DIR=$(subst ','\'',$(DIR))' >&2; exit 2,:)
	@$(zone_skip_no_exec) cd $(ZONE_ROOT) && $(if $(ZONE_TEST_FILE_KIND),CODETEAM_TEST_GROUP=$(ZONE_TEST_FILE_KIND) )$(ZONE_TOOL) job submit --class $(or $(CLASS),dev) --wait $(ZONE_JOB_WAIT) --key '$(subst ','\'',$(ZONE_TEST_ONE_KEY))' --scope "$(DIR)" $(ZONE_TEST_ONE_FLAGS) -- sh -c '$(ZONE_TEST_ONE_CMD)'

# zone-check: the type-check zone-tool runs before every test run (the product's `make check`, or the manifest's
# ZONE_CHECK_CMD); a test run on code that fails it is refused (Bob, 2026-11-06). Run it after each batch of edits.
# A command-line GROUP (make zone-check GROUP=integration) reaches the check in its environment, so a product whose
# test targets exist only for their GROUP compiles them; zone-tool keeps each group's clean result apart (D352),
# except that ZONE_CHECK_GROUP_BLIND=1 with ZONE_CHECK_CMD set and no TARGET keeps one result for every group.
# A plain zone-check (no GROUP or TARGET on its command line) runs `zone-tool check --all-groups`, which leaves GROUP
# unset, so `make check` compiles every group the package has a test folder for; zone-tool keeps that clean result
# under its own scope, or, with ZONE_CHECK_GROUP_BLIND=1 and ZONE_CHECK_CMD set, under the DIR's scope that every group
# shares. An environment GROUP or CODETEAM_TEST_GROUP does not change this. The check before a test run
# and a direct zone-tool check (no --all-groups; the environment never stands in for it) pass GROUP: the caller's,
# else the run's group (Orc-Moot #3982).
# A command-line TARGET=<rustup triple>, with DIR a crate, makes it `cargo check --manifest-path <DIR>/Cargo.toml
# --all-targets --target <triple>` through bin/cargo (the build queue) instead; its clean result is kept apart per triple.
# Only a command-line TARGET counts: it reaches zone-tool as ZONE_CHECK_TARGET, which the recipe always sets (empty
# otherwise), so an environment TARGET or ZONE_CHECK_TARGET changes nothing.
# A ' in TARGET is escaped as for the key above, so the value reaches zone-tool unchanged.
zone-check:
	@cd $(ZONE_ROOT) && ZONE_CHECK_TARGET='$(if $(filter command line,$(origin TARGET)),$(subst ','\'',$(TARGET)))' $(ZONE_TOOL) check $(if $(filter command line,$(origin GROUP) $(origin TARGET)),,--all-groups )$(DIR)

zone-test-status:
	@cd $(ZONE_ROOT) && $(ZONE_TOOL) test-status

# test-one for a repo with no Makefile of its own (a repo zone.mk reaches only through
# MAKEFILES). Any of GNUmakefile, makefile or Makefile at the root counts as having one;
# then this rule is not defined and the repo's own test-one is the only one.
# zone-tool test-one runs pytest and the tests/*.sh of DIR, from the root, and the scripts in
# tests/unit, tests/integration and tests/validation (the repo's, and DIR's own tests/<kind>), the files the landing
# tool runs, each in its own group. A non-blank PYTEST_ARGS (see zone-test-one above) limits the run to the pytest legs and adds its words to pytest, or, when it names pytest files, to those files only in the run's group, one pytest process per folder's files as planned files run (a named file of another group refuses the run; INTERFACE.md). DIR=. (or any DIR
# that resolves to the root, such as ./) means the lane's owned paths (CODETEAM_OWNS, colon-separated): in a repo shared by several lanes a
# lane's zone path is `.`, so a zone-test of `.` must run only the paths that lane owns, not
# every lane's tests. With CODETEAM_OWNS empty zone-tool refuses rather than pass on no
# tests or run the whole repo.
ifeq ($(ZONE_ROOT_MAKEFILE),)
.PHONY: test-one
test-one:
	@test -n "$(DIR)" || { echo "test-one: set DIR"; exit 2; }
	@cd $(ZONE_ROOT) && $(ZONE_TOOL) test-one "$(DIR)"
endif

# warm: make a new worktree ready to work in, mechanically: copy the Rust build folder
# from WARM_FROM, then, in a tree with a zone, warm-build. WARM_BUILD=0 copies only.
# warm-build: compile the zone's tests without running them, Rust through sccache and Swift
# through Xcode's compile cache (MOOT_SWIFT_XCODE=1). Code compiled anywhere on this Mac
# before is not compiled again; the lead then rebuilds only what it changes. codeteam also
# runs it in the exchange worktree after a zone's push lands, so exchange's cargo-target
# and the compile cache hold the newest exchange code (BUILD-REBUILD 2.3, 2026-10-23).
WARM_BUILD ?= 1
.PHONY: warm-build zone-clean

# zone-clean: remove this worktree's build output (cargo-target, target, .build, DerivedData; node_modules' build
# caches are left). Everything removed is rebuilt on the next build; `make warm` clones back only WARM_DIRS
# (cargo-target). A product Makefile that
# has its own `clean` keeps it; this one is codeteam's, for every team (Bob, 2026-11-05: tessera had none).
CLEAN_DIRS ?= cargo-target target .build DerivedData
zone-clean:
	@cd $(ZONE_ROOT) && for d in $(CLEAN_DIRS); do if [ -d "$$d" ]; then du -sh "$$d" | sed 's/^/removing /'; rm -rf "$$d"; fi; done; echo "zone-clean: done"
warm:
	@cd $(ZONE_ROOT) && for d in $(WARM_DIRS); do $(ZONE_TOOL) warm --from $(WARM_FROM) --target $$d; done
	@if [ "$(WARM_BUILD)" = 1 ] && [ -n "$(ZONE)" ] && [ "$(ZONE)" != "." ]; then $(MAKE) --no-print-directory -C $(ZONE_ROOT) warm-build; fi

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
