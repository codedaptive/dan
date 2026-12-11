# ancestry: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def ancestry(team: Team) -> Callable[[str, str], bool]:
    # Cache repeated comparisons within this gate; an indeterminate git result must not admit a candidate.
    @cache
    def is_ancestor(a: str, b: str) -> bool:
        result = git(team.repo, "merge-base", "--is-ancestor", a, b, check=False)
        if result.returncode not in (0, 1):
            raise PromotionRefused(f"cannot determine git ancestry of {a} and {b} (exit {result.returncode})")
        return result.returncode == 0

    return is_ancestor
