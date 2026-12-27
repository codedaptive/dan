from collections.abc import Mapping


def is_listing_run(env: Mapping[str, str]) -> bool:
    return env.get("LIST", "").strip() not in ("", "0")
