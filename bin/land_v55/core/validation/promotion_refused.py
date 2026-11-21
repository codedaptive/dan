# promotion_refused: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
class PromotionRefused(Exception):
    """A Stage 7 refusal reason for the runner to log or the CLI to report."""
