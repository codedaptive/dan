from dan.model.publish_unmoved import PublishUnmoved


def origin_moved(verb: str, base: str, expected: str, answer: dict) -> PublishUnmoved:
    found = answer.get("found")
    prefix = f"ccwuji refused {verb} (origin-moved): origin's {base}"
    if found:
        return PublishUnmoved(base, expected, found, f"{prefix} is at {found}")
    return PublishUnmoved(base, expected, None, f"{prefix} position is unknown (ccwuji's answer has no found)")
