"""The environment variables a lane's code reads."""
import ast
import re

SHELL_VAR = re.compile(r"\$\{?([A-Z_][A-Z0-9_]*)")


def _environ(node: ast.AST) -> bool:
    return (isinstance(node, ast.Attribute) and node.attr == "environ") or (isinstance(node, ast.Name) and node.id == "environ")


def _key(node: ast.AST) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _read(node: ast.AST) -> str | None:
    """The constant name read by os.environ.get("X"), os.environ["X"] or os.getenv("X"), else None."""
    if isinstance(node, ast.Subscript) and _environ(node.value):
        return _key(node.slice)
    if not (isinstance(node, ast.Call) and node.args):
        return None
    func = node.func
    if isinstance(func, ast.Attribute) and func.attr == "get" and _environ(func.value):
        return _key(node.args[0])
    if (isinstance(func, ast.Attribute) and func.attr == "getenv") or (isinstance(func, ast.Name) and func.id == "getenv"):
        return _key(node.args[0])
    return None


def env_items(tree: ast.Module | None, shell_text: str | None) -> set[str]:
    """From a Python tree, the constant names read through os.environ or os.getenv (writes count too, since
    os.environ["X"] = ... is a subscript as well); from a shell script, every upper-case $X or ${X...}."""
    if tree is not None:
        return {name for name in map(_read, ast.walk(tree)) if name}
    return set(SHELL_VAR.findall(shell_text or ""))
