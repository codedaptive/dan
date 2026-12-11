from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def require_ready(t, step, features, tip):
    missing = [d for d in host.deciders(t) if d not in host.ready_names(t, step, features, tip)]
    if missing:
        host.sys.exit(f"waiting for READY from {', '.join(missing)} for `{host.ready_text(step, features, tip)}`.\n"
                 f"Each posts: {t.cmd('ready')} <name> {step} {' '.join(sorted(features))}")
