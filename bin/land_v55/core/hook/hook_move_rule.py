# hook_move_rule: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def hook_move_rule(team: Team) -> str:
    landing, integration = f"refs/heads/{team.landing}", f"refs/heads/{team.integration}"
    if team.lab:
        return f'case "$ref" in {integration}) ;; *) git merge-base --is-ancestor "$new" "{integration}" && continue;; esac'
    base = f"refs/heads/{team.m.get('base', 'main')}"
    return (f'case "$ref" in {landing}) ;; {integration})\n'
            f'    [ "$new" = "$(git rev-parse {shlex.quote(base)})" ] && continue\n'
            '    echo "refused: integration must copy base" >&2; exit 1;; *)\n'
            f'    git merge-base --is-ancestor "$new" "{landing}" && continue\n'
            '    echo "refused: base must be on landing" >&2; exit 1;; esac')
