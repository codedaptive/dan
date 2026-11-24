"""The CODETEAM_ names a module binds to its top-level constants."""
import ast

from interface.env_mapping_key import CODETEAM_NAME


def _bound(stmt: ast.stmt) -> ast.expr | None:
    if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
        return stmt.value
    if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
        return stmt.value
    return None


def env_constants(tree: ast.Module) -> set[str]:
    """Every string literal matching CODETEAM_NAME that a top-level NAME = "..." (or NAME: T = "...") binds."""
    return {
        value.value
        for value in map(_bound, tree.body)
        if isinstance(value, ast.Constant) and isinstance(value.value, str) and CODETEAM_NAME.fullmatch(value.value)
    }
