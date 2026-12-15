"""Imports visible to the layer check, including calls that bypass a static import."""
import ast
from importlib.util import resolve_name


def argument(call, position, *names):
    if len(call.args) > position:
        return call.args[position]
    return next((kw.value for kw in call.keywords if kw.arg in names), None)


def call_target(call, aliases):
    """Return a literal module for normal checking, or the exact call for a forbidden dynamic edge."""
    func = call.func
    if isinstance(func, ast.Attribute):
        name = func.attr
    elif isinstance(func, ast.Name):
        name = aliases.get(func.id, func.id)
    else:
        return None
    if name in ("import_module", "__import__"):
        module = argument(call, 0, "name")
        if isinstance(module, ast.Constant) and isinstance(module.value, str):
            if not module.value.startswith(("dan", ".")):
                return module.value, False
        # A computed name cannot be checked against the layer table.
        return ast.unparse(call), True
    if name in ("spec_from_file_location", "spec_from_loader", "load_source") or name.endswith("Loader"):
        path = argument(call, 1, "location", "path", "file_path")
    elif name in ("exec_module", "load_module", "run_path", "zipimporter"):
        path = argument(call, 0, "path_name")
    else:
        return None
    if isinstance(path, ast.Constant) and isinstance(path.value, str):
        if "/lib/dan/" not in "/" + path.value.replace("\\", "/"):
            return None
    return ast.unparse(call), True


def imports(tree, package, modules):
    # Resolve aliases before checking calls, even when a local import occurs later in the file.
    nodes = [node for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom, ast.Call))]
    aliases = {alias.asname: alias.name for node in nodes if isinstance(node, ast.ImportFrom)
               for alias in node.names if alias.asname}
    for node in nodes:
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name, False
        elif isinstance(node, ast.ImportFrom):
            base = resolve_name("." * node.level + (node.module or ""), package)
            for alias in node.names:
                child = f"{base}.{alias.name}"
                yield node.lineno, child if child in modules else base, False
        elif isinstance(node, ast.Call) and (target := call_target(node, aliases)):
            yield node.lineno, *target
