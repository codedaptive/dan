"""bin/codeteam's module-level values of its doors section (settings, texts, caches), in its source order, kept in one
file rather than one each; bind writes every name in __all__ into bin/codeteam's namespace."""
from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs

__all__ = ('OWN_TRAILERS', 'FEATURE_RE', 'FEATURE_TRAILER', 'FEATURE_SUBJECT', 'LANE_TRAILER',)


# Trailers codeteam writes itself, which a squash never carries: the squash's own (Feature, Lane, Untested,
# Squashes) and accept's working records (Request, Worktree: K-764, Bob 2026-10-28, option a). Everything a
# lane wrote, such as push-checks' reasons, is carried (PC1).
OWN_TRAILERS = {"feature", "features", "lane", "untested", "squashes", "request", "worktree"}
FEATURE_RE = host.re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
FEATURE_TRAILER = host.re.compile(r"^Feature: *(\S+)", host.re.M)
FEATURE_SUBJECT = host.re.compile(r"\(feature ([A-Za-z0-9][A-Za-z0-9._-]*)\)")
LANE_TRAILER = host.re.compile(r"^Lane: *(\S+)", host.re.M)
