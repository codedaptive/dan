# Sourced by a bash case runner: runs only the cases CODETEAM_RIT_SELECTOR picks (name_picks.py's rule).

# case_picked NAME: 0 when no selector is set or the selector picks NAME.
case_picked() {
    [ -n "$CODETEAM_RIT_SELECTOR" ] || return 0
    printf '%s' "$1" | /opt/homebrew/bin/python3 "$(dirname "${BASH_SOURCE[0]}")/name_picks.py" "$CODETEAM_RIT_SELECTOR"
}
