from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def squash_message(subject, body_lines, trailers):
    """A squash's message: the subject, the `Squashes:` list in the body, and a last paragraph of
    trailers only, so git (and push-checks, through %(trailers)) reads every one (PC1: with the list
    in that paragraph, git read no trailers at all)."""
    return f"{subject}\n\nSquashes:\n{body_lines}\n\n" + "\n".join(trailers) + "\n"
