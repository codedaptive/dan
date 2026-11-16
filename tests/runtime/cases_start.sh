# Sourced by a bash case runner: ends the run early when CODETEAM_RIT_SELECTOR picks none of its check() case names.

# cases_start FILE: picks_a_case.py reads the case names of FILE's check() calls and applies picks.py's rule to them.
# A selector that picks none reports it and exits 0, before any setup runs; any other answer (a case picked, or no
# decision because the runner could not be read) lets the run go on, and only the cases the selector picks are reported.
cases_start() {
    [ -n "$CODETEAM_RIT_SELECTOR" ] || return 0
    local rc=0
    /opt/homebrew/bin/python3 "$(dirname "${BASH_SOURCE[0]}")/picks_a_case.py" "$CODETEAM_RIT_SELECTOR" "$1" || rc=$?
    if [ "$rc" -eq 1 ]; then
        echo "run.sh: CODETEAM_RIT_SELECTOR=$CODETEAM_RIT_SELECTOR picks no case; nothing ran"
        echo "== 0 passed, 0 failed"
        exit 0
    fi
    echo "run.sh: CODETEAM_RIT_SELECTOR=$CODETEAM_RIT_SELECTOR: only the cases it names are reported"
}
