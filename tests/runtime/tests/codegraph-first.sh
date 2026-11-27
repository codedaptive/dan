#!/bin/bash
# codegraph-first.py: a code-symbol search by rg/grep is stopped once with the CodeGraph command; prose, docs,
# config, logs, pipes and marked commands pass (Bob, 2026-11-05).
# Run with CODETEAM_TEST_GROUP=integration make zone-test-one DIR=tests/runtime/tests/codegraph-first.sh
if [ "${CODETEAM_TEST_GROUP:-unit}" = unit ]; then
  echo "skip codegraph-first.sh: runs the real codegraph-first hook as a subprocess: integration and validation groups only; run with CODETEAM_TEST_GROUP=integration make zone-test-one DIR=tests/runtime/tests/codegraph-first.sh"
  exit 0
fi
H="$(cd "$(dirname "$0")/../../.." && pwd)/share/claude-hooks/codegraph-first.py"
W=/Users/bob/devlop/team-moot/workcrews/X/requests/agent-test
PASS=0; FAIL=0
run() { python3 -c 'import json,sys; print(json.dumps({"tool_name":"Bash","tool_input":{"command":sys.argv[1]},"cwd":sys.argv[2]}))' "$1" "$W" \
        | CODEGRAPH_FIRST_TEST=1 /opt/homebrew/bin/python3 "$H" >/dev/null 2>&1; echo $?; }
expect() { got=$(run "$2"); if [ "$got" = "$1" ]; then PASS=$((PASS+1)); echo "  PASS $3"; else FAIL=$((FAIL+1)); echo "  FAIL $3 (exit $got, wanted $1): $2"; fi; }
expect 2 'rg -n "EstateCatalog" packages/kits'                    "CamelCase symbol in code is stopped"
expect 2 'sudo rg -n "EstateCatalog" packages/kits'               "sudo wrapped CamelCase search is stopped"
expect 2 'doas rg -n "EstateCatalog" packages/kits'               "doas wrapped CamelCase search is stopped"
expect 2 'sudo -s rg -n EstateCatalog packages/kits'              "sudo shell CamelCase search is stopped"
expect 2 'rg -nw resolve_argv0_dispatch apps/mootx01'               "snake_case symbol is stopped"
expect 2 'sudo -u bob rg -nw resolve_argv0_dispatch apps/mootx01'   "sudo user snake_case search is stopped"
expect 2 'grep -rn "LocusKit::open" packages'                       "a::path is stopped"
expect 2 'rg "\bopenReader\(" -t rust'                              "word-bounded call is stopped"
expect 2 'cd packages/kits/AKit && rg -n Estate.open .'             "Type.member after cd is stopped"
expect 2 'rg -n "capturedAt|writeInstant|collectNow" packages/kits'   "an alternation of symbols is stopped"
expect 2 'grep -n "fn temp_sqlite_path" rust/src/lib.rs'             "a definition search is stopped"
expect 0 'rg -n "MigrationBenchmark|now and then" packages'           "an alternation with prose passes"
expect 0 'rg -n "EstateCatalog" docs/reference'                     "docs pass"
expect 0 'sudo rg -n "EstateCatalog" docs/reference'                "sudo wrapped docs search passes"
expect 0 'rg -n "EstateCatalog" CHANGELOG.md README.md'             ".md files pass"
expect 0 'rg -n "timeout" Cargo.toml'                               "config passes"
expect 0 'rg -n "failed to open" packages'                          "a phrase passes"
expect 0 'rg -n todo packages'                                      "a plain lowercase word passes"
expect 0 'git log --oneline | grep EstateCatalog'                   "grep on a pipe passes"
expect 0 'rg --files | rg Estate'                                   "file listing passes"
expect 0 'rg -l "EstateCatalog" packages # codegraph-checked: string in a macro' "the marker passes"
expect 0 'rg -n EstateCatalog -g "*.md"'                            "a .md glob passes"
expect 0 'rg -n EstateCatalog -t md'                           "--type md passes"
expect 0 'rg -n EstateCatalog /tmp/out.log'                         "a log passes"
expect 0 'codegraph grep EstateCatalog -p .'                        "codegraph itself passes"
expect 0 'make zone-test-one DIR=packages/kits/AKit'                "make passes"
out=$(python3 -c 'import json,sys; print(json.dumps({"tool_name":"Bash","tool_input":{"command":"rg -n EstateCatalog packages"},"cwd":"/tmp"}))' | /opt/homebrew/bin/python3 "$H" 2>&1; echo "exit=$?")
case "$out" in *exit=0*) PASS=$((PASS+1)); echo "  PASS outside the teams it does nothing";; *) FAIL=$((FAIL+1)); echo "  FAIL outside the teams: $out";; esac
out=$(python3 -c 'import json; print(json.dumps({"tool_name":"Bash","tool_input":{"command":"rg -n EstateCatalog packages"},"cwd":"/Users/bob/devlop/team-moot/workcrews/X","agent_type":"test-runner"}))' | CODEGRAPH_FIRST_TEST=1 /opt/homebrew/bin/python3 "$H" 2>&1; echo "exit=$?")
case "$out" in *exit=0*) PASS=$((PASS+1)); echo "  PASS test-runner (no CodeGraph tools) is never stopped";; *) FAIL=$((FAIL+1)); echo "  FAIL test-runner: $out";; esac
# The cd'd worktree is the repo this test runs in, so the suggestion's root is whatever git says it is.
R="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
out=$(python3 -c 'import json,sys; print(json.dumps({"tool_name":"Bash","tool_input":{"command":sys.argv[1]},"cwd":"/Users/bob/devlop/team-moot"}))' "cd $R; grep -rn \"func testEstateKeyService\" bin" | CODEGRAPH_FIRST_TEST=1 /opt/homebrew/bin/python3 "$H" 2>&1)
case "$out" in *"codegraph node testEstateKeyService -p $R "*) PASS=$((PASS+1)); echo "  PASS a definition search suggests the bare name, in the cd'd worktree";; *) FAIL=$((FAIL+1)); echo "  FAIL suggestion: $out";; esac
echo "== codegraph-first: $PASS passed, $FAIL failed"; [ $FAIL = 0 ]
