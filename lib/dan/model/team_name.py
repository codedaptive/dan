def team_name(product: object, stem: str) -> str:
    return product if isinstance(product, str) and product else stem
