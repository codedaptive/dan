# The most inner commands one hook process may judge (main.py judges one tool call per process). A substitution is
# judged under every folder and variables of its line, so nesting multiplies the work (about 3 to 4 times per level of
# `cd a; cd b; echo "$( )"`) past the hook's time limit, at which Claude Code lets the call run. 256 is far past any
# command a session writes and is judged well inside a second.
_BUDGET = 256
_judged = 0     # inner commands judged so far in this process


def inner_target(inners: list[str], judged: list[tuple[str, dict]], roots) -> tuple[str, bool] | None:
    """What the first of the substitutions' inner commands `inners` to write in the harness writes there, as
    bash_target gives it, each judged under every distinct (folder, variables) of `judged`: a substitution runs where
    and with what the part holding it runs, which a masked line (masked_substitutions) no longer ties to one part, so
    judging it under them all can only over-refuse. Used for a tool call's command and its substitutions
    (bash_target) and for the lines a part hands to an inner shell (line_target). Raises ValueError once more than
    _BUDGET inner commands have been judged, failing closed."""
    from harness_guard.bash_target import bash_target   # here, not at the top: bash_target imports part_target,
    #                                                     which imports line_target, which imports this
    global _judged
    distinct = [pair for i, pair in enumerate(judged) if pair not in judged[:i]]
    for inner in inners:
        for folder, view in distinct:
            _judged += 1
            if _judged > _BUDGET:
                raise ValueError(f"more than {_BUDGET} command substitution judgements on one command; run the "
                                 "nested substitutions on lines of their own")
            if hit := bash_target(inner, folder, roots, view):
                return hit
    return None
