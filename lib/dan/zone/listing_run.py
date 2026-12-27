from collections.abc import Mapping


def listing_run(env: Mapping[str, str]) -> bool:
    return env.get("LIST", "").strip() not in ("", "0")
