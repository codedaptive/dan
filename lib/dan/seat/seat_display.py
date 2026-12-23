from collections.abc import Collection, Mapping


def seat_display(manifest: Mapping[str, object], key: str, lanes: Collection[str]) -> str:
    if key == "orc":
        name = manifest.get("orc_name")
        if isinstance(name, str) and name:
            return name
        product = str(manifest["product"])
        return f"Orc-{product[:1].upper()}{product[1:]}"
    return f"Coord-{key}" if key in lanes else key
