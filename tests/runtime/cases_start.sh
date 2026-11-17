# Sourced by a bash case runner: ends the run early when CODETEAM_RIT_SELECTOR picks none of its case names.

# cases_start FILE: picks_a_case.py reads the case names of FILE's check and step calls and applies picks.py's rule to them.
# Exit 1 (a selector that picks none) reports it and exits 0, before any setup runs; exit 0 (a case picked) or 2 (no
# decision: the runner could not be read, or reading its names raised an error) lets the run go on: the picked cases
# run with every setup step (a body that leaves state a later case reads), and only the picked cases are reported.
cases_start() {
    [ -n "$CODETEAM_RIT_SELECTOR" ] || return 0
    local rc=0
    /opt/homebrew/bin/python3 "$(dirname "${BASH_SOURCE[0]}")/picks_a_case.py" "$CODETEAM_RIT_SELECTOR" "$1" || rc=$?
    if [ "$rc" -eq 1 ]; then
        echo "run.sh: CODETEAM_RIT_SELECTOR=$CODETEAM_RIT_SELECTOR picks no case; nothing ran"
        echo "== 0 passed, 0 failed"
        exit 0
    fi
    echo "run.sh: CODETEAM_RIT_SELECTOR=$CODETEAM_RIT_SELECTOR: only the cases it names run, with the setup steps"
}
