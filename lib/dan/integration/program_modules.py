"""Find the files whose promotion must restart a program, including older share-based checkouts."""
import ast
import re
from pathlib import Path

from dan.zone.storage import is_file

_ROOTS = {"dan": "lib", "buildq": "bin"}
_IMPORT = re.compile(r"^[ \t]*((?:from|import)[ \t]+[^\n]+)", re.M)
BY_PATH = re.compile(r"[\"'](codeteam_\w+)\.py[\"']")


def _imports(text, source):
    # Also follow literal import lines in docstrings and incomplete checkout files.
    try:
        tree = ast.parse(text)
    except SyntaxError:
        fragments = [text]
        statements = []
    else:
        fragments, statements = [], []
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                statements.append(node)
            elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
                if isinstance(node.value.value, str):
                    fragments.append(node.value.value)
    for fragment in fragments:
        for line in _IMPORT.findall(fragment):
            try:
                statements.append(ast.parse(line).body[0])
            except SyntaxError:
                continue
    package = Path(source).parts[1:-1]
    for node in statements:
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            prefix = ()
            if node.level:
                if node.level > len(package):
                    continue
                prefix = package[:len(package) + 1 - node.level]
            name = ".".join((*prefix, node.module)) if node.module else ".".join(prefix)
            yield name
            for alias in node.names:
                if alias.name != "*":
                    yield f"{name}.{alias.name}"


def _paths(name, root, ports):
    parts = name.split(".")
    if parts[0] in _ROOTS:
        folder = Path(_ROOTS[parts[0]])
        for part in parts:
            folder /= part
            yield str(folder / "__init__.py")
        yield str(folder.with_suffix(".py"))
    elif re.fullmatch(r"codeteam_\w+", parts[0]):
        module = f"share/{parts[0]}.py"
        if is_file(root / module, ports=ports):
            yield module
            for path in ports.files.glob(root / "share", f"{parts[0]}_*.py"):
                yield path.relative_to(root).as_posix()


def program_modules(root: Path, program: str, *, ports) -> set[str]:
    found, visited, todo = set(), set(), [program]
    while todo:
        source = todo.pop()
        if source in found or not is_file(root / source, ports=ports):
            continue
        found.add(source)
        text = ports.files.read_text(root / source)
        names = set(_imports(text, source)) | set(BY_PATH.findall(text))
        for name in names - visited:
            todo.extend(_paths(name, root, ports))
        visited.update(names)
    return found
