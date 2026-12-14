"""The CODETEAM_ key a mapping read or write, or a helper call, names, whatever the mapping or helper is."""
import ast
import re

from interface.callee import callee

# Only codeteam's own prefix: a mapping other than os.environ (a copied env dict, a config's env table) holds
# environment variables only by convention, and cfg.get("mode") must not be listed as one.
CODETEAM_NAME = re.compile(r"CODETEAM_[A-Z0-9_]+")


def _codeteam(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str) and CODETEAM_NAME.fullmatch(node.value):
        return node.value
    return None


def env_mapping_key(node: ast.AST) -> str | None:
    """The literal CODETEAM_X in <any receiver>["CODETEAM_X"] (a write is a subscript too), or as the first argument
    of any call: <any receiver>.get("CODETEAM_X", ...) or a helper that reads the variable, such as bin/codeteam-slot's
    env_seconds("CODETEAM_BUILDQ_STALE", 60); else None."""
    if isinstance(node, ast.Subscript):
        return _codeteam(node.slice)
    if isinstance(node, ast.Call) and node.args:
        # partial(helper, key, ...) binds the first argument of a later helper call.
        if callee(node) == "partial" and len(node.args) > 1:
            return _codeteam(node.args[1])
        return _codeteam(node.args[0])
    return None
