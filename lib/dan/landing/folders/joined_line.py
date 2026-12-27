def joined_line(wo: str, bookmark: str, rows: list[dict]) -> str:
    prefix = f"joined {wo}: {bookmark}"
    if not rows:
        return prefix
    items = []
    for row in rows:
        name = row["zone"]
        if request := row.get("request"):
            name += "/" + request.removeprefix("rwt-")
        items.append(f"{name} {row['tip'][:8]}")
    return prefix + " with " + ", ".join(items)
