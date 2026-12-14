"""A session's herdr status, or None when herdr has nothing on it."""


def _status(sess):
    return (sess.get("herdr") or {}).get("status")
