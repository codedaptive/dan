from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def check_feature(f):
    if not host.FEATURE_RE.match(f):
        host.sys.exit(f"feature name '{f}': use letters, digits, dot, dash and underscore")
    return f
