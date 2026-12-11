"""catalog_constants: the literal top-level constants of the catalog's generate.py (MODEL, the hook tables, REQUIRED_ENV,
the memory server name), read with ast so the catalog's script is never imported or run."""
import ast
from pathlib import Path


def catalog_constants(catalog: Path) -> dict:
    """Returns name -> value for every top-level `NAME = <literal>` in <catalog>/generate.py; a computed value is skipped."""
    found = {}
    for node in ast.parse((Path(catalog) / "generate.py").read_text()).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                found[node.targets[0].id] = ast.literal_eval(node.value)
            except ValueError:
                continue
    return found
