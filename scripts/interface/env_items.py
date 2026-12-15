"""The environment variables a lane's code reads."""
import ast

from interface.env_constants import env_constants
from interface.env_mapping_key import env_mapping_key
from interface.shell_env_reads import shell_env_reads


def _environ(node: ast.AST) -> bool:
    # Session jobs use the environment mapping supplied by the program.
    if isinstance(node, ast.Attribute) and node.attr == "env":
        owner = node.value
        return (isinstance(owner, ast.Name) and owner.id == "ports"
                or isinstance(owner, ast.Attribute) and owner.attr == "ports")
    return (isinstance(node, ast.Attribute) and node.attr == "environ") or (isinstance(node, ast.Name) and node.id == "environ")


def _key(node: ast.AST) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _read(node: ast.AST) -> str | None:
    """The literal name read by os.environ.get("X"), os.environ["X"] or os.getenv("X") (any name), or by any other
    mapping's ["CODETEAM_X"] or any call whose first argument is "CODETEAM_X", .get or a helper (env_mapping_key),
    else None."""
    if isinstance(node, ast.Subscript):
        return _key(node.slice) if _environ(node.value) else env_mapping_key(node)
    if not (isinstance(node, ast.Call) and node.args):
        return None
    func = node.func
    if isinstance(func, ast.Attribute) and func.attr == "get" and _environ(func.value):
        return _key(node.args[0])
    if (isinstance(func, ast.Attribute) and func.attr == "getenv") or (isinstance(func, ast.Name) and func.id == "getenv"):
        return _key(node.args[0])
    return env_mapping_key(node)


def env_items(tree: ast.Module | None, shell_text: str | None) -> set[str]:
    """From a Python tree, the literal names _read finds (writes count too, since os.environ["X"] = ... is a
    subscript as well), plus every CODETEAM_X a top-level constant binds (env_constants). The constant rule is
    file-wide rather than tied to a key use because one file is read at a time, and such a constant is often
    defined in one module and used as a key in another (share/codeteam_hang.py's CPU_ENV, read by
    share/codeteam_hang_settings.py). From a shell script, every upper-case $X or ${X...} it reads from its
    environment, leaving out names it sets itself before reading them (shell_env_reads)."""
    if tree is not None:
        return {name for name in map(_read, ast.walk(tree)) if name} | env_constants(tree)
    return shell_env_reads(shell_text or "")
