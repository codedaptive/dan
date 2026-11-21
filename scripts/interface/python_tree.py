"""The parsed module of a tracked file that is Python, or None."""
import ast
from pathlib import PurePosixPath


def python_tree(rel: str, text: str) -> ast.Module | None:
    """A .py file, a script with a python shebang, or an extensionless file with no shebang (bin/ tools are
    often Python without either) is parsed; any other file, or one that does not parse, gives None."""
    first = text.split("\n", 1)[0]
    suffix = PurePosixPath(rel).suffix
    if not (suffix == ".py" or (first.startswith("#!") and "python" in first) or (not suffix and not first.startswith("#!"))):
        return None
    try:
        return ast.parse(text)
    except (SyntaxError, ValueError):
        return None
