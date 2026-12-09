from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def v55_req_finished(t):
    """finished(ref) for branch_leftovers under [land] v55: whether the request a req/<zone>/rwt-<request> ref names
    is finished. zone is everything between req/ and the last /, request the last part without its rwt- prefix. A
    live record <root>/land/wo/<request>.json or the request's folder <root>/wo/<zone>/<request> -> not finished;
    otherwise finished exactly when request is one of the names in a published row's wos (published_wos, read once
    per call of this function). A retired record alone finishes nothing; a team with no root finishes nothing."""
    root = getattr(t, "root", None)
    if not root:
        return lambda ref: False
    root = host.Path(root)
    published = host.published_wos(t)

    def finished(ref):
        zone, _, last = ref.removeprefix("req/").rpartition("/")
        request = last.removeprefix("rwt-")
        if (root / "land" / "wo" / f"{request}.json").exists() or (root / "wo" / zone / request).exists():
            return False
        return request in published
    return finished
