"""Whether a parsed Cargo.toml declares a package (is_cargo_package_table)."""


def is_cargo_package_table(manifest: dict | None) -> bool:
    return isinstance((manifest or {}).get("package"), dict)
