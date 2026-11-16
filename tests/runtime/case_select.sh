# Sourced by a bash case runner: runs only the cases CODETEAM_RIT_SELECTOR picks (name_picks.py's rule).
CASE_SELECT_PICKS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/name_picks.py"

# cases_start FILE: a selector that picks nothing in FILE's text reports it and exits 0, before any setup runs.
cases_start() {
    [ -n "$CODETEAM_RIT_SELECTOR" ] || return 0
    if ! /opt/homebrew/bin/python3 "$CASE_SELECT_PICKS" "$CODETEAM_RIT_SELECTOR" < "$1"; then
        echo "run.sh: CODETEAM_RIT_SELECTOR=$CODETEAM_RIT_SELECTOR picks no case; nothing ran"
        echo "== 0 passed, 0 failed"
        exit 0
    fi
    echo "run.sh: CODETEAM_RIT_SELECTOR=$CODETEAM_RIT_SELECTOR: only the cases it names run"
}

# case_picked NAME: 0 when no selector is set or the selector picks NAME.
case_picked() {
    [ -n "$CODETEAM_RIT_SELECTOR" ] || return 0
    printf '%s' "$1" | /opt/homebrew/bin/python3 "$CASE_SELECT_PICKS" "$CODETEAM_RIT_SELECTOR"
}
