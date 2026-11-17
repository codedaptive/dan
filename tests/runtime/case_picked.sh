# Sourced by a bash case runner: whether CODETEAM_RIT_SELECTOR picks a case name (picks.py's rule).

# case_picked NAME: 0 when no selector is set or the selector picks NAME.
case_picked() {
    [ -n "$CODETEAM_RIT_SELECTOR" ] || return 0
    printf '%s' "$1" | /opt/homebrew/bin/python3 "$(dirname "${BASH_SOURCE[0]}")/picks.py" "$CODETEAM_RIT_SELECTOR"
}
