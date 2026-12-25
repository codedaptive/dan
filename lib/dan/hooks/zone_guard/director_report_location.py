from dan.hooks.zone_guard.manifest_table import manifest_table


def director_report_location(ctx, location: object) -> bool:
    product = manifest_table(ctx).get("product")
    if not isinstance(location, str) or not isinstance(product, str) or not product:
        return False
    return location.startswith(f"directors/{product.lower()}/reports/") and ".." not in location.split("/")
