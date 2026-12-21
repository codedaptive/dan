"""House rule §2. Check Dan source without importing the packages under review."""
import ast
import sys
from pathlib import PurePosixPath

from .layers_imports import imports

# Cross-package dependencies in addition to the standard library.
ALLOWED = {
    "data": (),
    "pure": ("data",),
    "ports": ("data",),
    "logic": ("data", "pure", "ports", "logic"),
    "adapters": ("data", "pure", "ports"),
    "fakes": ("data", "pure", "ports"),
    "contracts": ("data", "pure", "ports"),
    "testing": ("data", "pure", "ports", "fakes", "contracts"),
    "program": ("data", "pure", "ports", "logic", "adapters", "program", "fakes", "contracts", "testing"),
}

# Each step may use all earlier steps in its chain. Siblings are independent.
LOGIC_CHAINS = (
    ({"team"}, {"lists"}, {"patrol"}, {"scheduler"}, {"deck", "cli", "plugin", "screen"}),
    ({"zone"}, {"hooks"}),
    ({"zone", "buildq"}, {"wujiflow"}, {"runtime"}, {"landing"}),
    ({"zone"}, {"integration"}, {"landing"}),
    ({"seat"}, {"scheduler", "runtime", "team"}),
)


def permitted(module, target, owners, kinds):
    source = owners[module]
    kind = kinds[source]
    if not target.startswith("dan.") and target != "dan":
        return (kind == "program" or target.split(".")[0] in sys.stdlib_module_names
                or (target == "pytest" and (kind == "contracts" or source == "dan.tests")))
    owner = owners.get(target)
    other = kinds.get(owner)
    # Two adapter modules may share the same __init__.py. Check before the same-package shortcut.
    if kind == other == "adapters":
        return False
    # Only pytest's fixture discovery file may import the contract wiring.
    if module == "dan.contracts.conftest" and owner == "dan.contracts.program":
        return other == "program"
    if source == owner:
        return True
    if other not in ALLOWED.get(kind, ()):
        return False
    if kind == other == "logic":
        left, right = source.split(".")[1], owner.split(".")[1]
        return left == right or any(left in step and any(right in earlier for earlier in chain[:i])
                                    for chain in LOGIC_CHAINS for i, step in enumerate(chain))
    return True


def package_kind(tree, name, path):
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "KIND" for t in node.targets):
            if isinstance(node.value, ast.Constant):
                kind = node.value.value
                if (kind == "root" if name == "dan" else kind in ALLOWED):
                    return kind
    raise AssertionError(f"{path}: declare KIND")


def invalid_plugins(tree, expected, has_wiring):
    """Pytest imports plugins by name. Allow only a literal declaration at module scope."""
    valid = set()
    for statement in tree.body:
        match statement:
            case ast.Assign(targets=[ast.Name(id="pytest_plugins") as target], value=value):
                pass
            case ast.AnnAssign(target=ast.Name(id="pytest_plugins") as target, value=value):
                pass
            case _:
                continue
        if isinstance(value, (ast.List, ast.Tuple)) and len(value.elts) == 1:
            value = value.elts[0]
        if has_wiring and isinstance(value, ast.Constant) and value.value == expected:
            valid.add(target)
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id == "pytest_plugins" and node not in valid:
            yield node.lineno
        if isinstance(node, ast.alias) and (node.asname or node.name) == "pytest_plugins":
            yield node.lineno


def layer_index(files):
    """Index every module and its owning package once, even when checking sources in batches."""
    modules, kinds, owners = {}, {}, {}
    for path, text in files.items():
        name = ("dan." + path[:-3].replace("/", ".")).removesuffix(".__init__")
        modules[path] = name
        if PurePosixPath(path).name == "__init__.py":
            kinds[name] = package_kind(ast.parse(text, filename=path), name, path)
            owners[name] = name
        else:
            owners[name] = name.rpartition(".")[0]
    return modules, kinds, owners


def violations(files, allowlist=(), *, index=None):
    """Check sources against the full index. A missing allowlisted file is always stale.

    Allowlist lines name one exact violation, e.g. team/run.py:2 -> dan.adapters.git.
    """
    modules, kinds, owners = layer_index(files) if index is None else index
    errors = []
    unused = {edge for edge in allowlist if not edge.startswith("# ")
              and (edge.partition(":")[0] in files or edge.partition(":")[0] not in modules)}
    for path, text in files.items():
        module = modules[path]
        tree = ast.parse(text, filename=path)
        source = owners[module]
        assert source in kinds, f"{path}: add __init__.py declaring KIND"
        if module != "dan":
            assert module.rpartition(".")[0] in kinds, f"{path}: missing parent package"
        if kinds[source] == "contracts":
            expected = f"dan.contracts.program.{module.rsplit('.', 1)[-1]}"
            for line in invalid_plugins(tree, expected, kinds.get(owners.get(expected)) == "program"):
                errors.append(f"{path}:{line}: pytest_plugins must name only {expected}")
        for line, target, dynamic in imports(tree, source, owners):
            if not dynamic and permitted(module, target, owners, kinds):
                continue
            edge = f"{path}:{line} -> {target}"
            if edge in unused:
                unused.remove(edge)
                continue
            other = "dynamic" if dynamic else kinds.get(owners.get(target), "external")
            fix = ("use dan.ports and wire the adapter in the program" if other == "adapters"
                   else "use a static import" if dynamic else "move the dependency to a permitted lower package")
            errors.append(f"{edge} ({kinds[source]} -> {other}): {fix}")
    errors.extend(f"stale allowlist entry: {edge}" for edge in sorted(unused))
    return errors
