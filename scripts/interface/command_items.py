"""The commands a file offers: its own name when it sits in a bin/ folder, its argparse verbs and arguments, and
the verbs of its dispatch tables (dispatch_items).

Argparse is read from the syntax tree statement by statement, in source order. A name bound to ArgumentParser(...)
is a top parser; add_subparsers, add_argument_group and add_mutually_exclusive_group pass their parser's words
on; add_parser("verb") adds the verb; add_argument names the first --long option, else its first name. A nested
function sees the names its enclosing scope bound before it. A local helper that returns `<sub>.add_parser(param)`
(parser_helper) counts as add_parser at each call, its own add_argument calls given to every verb it makes. A
`for x in (<string literals>):` loop runs its body once per string, x standing for it. Both branches of an `if`
count. Not seen: verbs from other variables, parsers passed in as parameters or kept on attributes, and helpers
of any other shape.
"""
import ast
from pathlib import PurePosixPath

from interface.command_name import command_name
from interface.dispatch_items import dispatch_items
from interface.parser_helper import parser_helper

PASS_ON = {"add_subparsers", "add_argument_group", "add_mutually_exclusive_group"}
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


def _word(node: ast.AST, consts: dict[str, str]) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return consts.get(node.id) if isinstance(node, ast.Name) else None


def _name(call: ast.Call, consts: dict[str, str]) -> str | None:
    words = [word for word in (_word(arg, consts) for arg in call.args) if word]
    return next((word for word in words if word.startswith("--")), words[0] if words else None)


def _literal_loop(stmt: ast.stmt) -> list[str] | None:
    if not (isinstance(stmt, ast.For) and isinstance(stmt.target, ast.Name) and isinstance(stmt.iter, (ast.Tuple, ast.List))):
        return None
    values = [elt.value for elt in stmt.iter.elts if isinstance(elt, ast.Constant) and isinstance(elt.value, str)]
    return values if values and len(values) == len(stmt.iter.elts) else None


def _parts(stmt: ast.stmt) -> tuple[list[ast.AST], list[list[ast.stmt]]]:
    """(the expression nodes of stmt itself, its statement bodies in order)."""
    nodes, bodies = [], []
    for _, value in ast.iter_fields(stmt):
        for node in value if isinstance(value, list) else [value]:
            if isinstance(node, ast.stmt):
                bodies.append([node])
            elif isinstance(node, (ast.excepthandler, ast.match_case)):
                bodies.append(node.body)
            elif isinstance(node, ast.AST):
                nodes.extend(ast.walk(node))
    return nodes, bodies


def _helper_step(call: ast.Call, shape, words: dict, consts: dict) -> tuple[list[str] | None, list[list[str]]]:
    """A call to a parser_helper: the verb it makes, with the helper's own arguments under it."""
    base = words.get(shape.receiver)
    verb = _word(call.args[shape.verb_at], consts) if len(call.args) > shape.verb_at else None
    if base is None or verb is None:
        return None, []
    made = [*base, verb]
    return made, [made, *([*made, argument] for argument in shape.arguments)]


class _Walk:
    def __init__(self, command: str) -> None:
        self.command, self.items = command, set()

    def body(self, stmts: list[ast.stmt], words: dict, consts: dict, helpers: dict) -> None:
        for stmt in stmts:
            if isinstance(stmt, FUNCTIONS):
                shape = parser_helper(stmt)
                if shape is not None:
                    helpers[stmt.name] = shape
                self.body(stmt.body, dict(words), {}, dict(helpers))
                continue
            values = _literal_loop(stmt)
            for value in values or [None]:
                self.statement(stmt, words, {**consts, stmt.target.id: value} if values else consts, helpers)

    def statement(self, stmt: ast.stmt, words: dict, consts: dict, helpers: dict) -> None:
        nodes, bodies = _parts(stmt)
        targets = [t.id for t in stmt.targets if isinstance(t, ast.Name)] if isinstance(stmt, ast.Assign) else []
        # Inner calls of a chain start where the outer one does and end first, so they sort before it.
        calls = sorted((node for node in nodes if isinstance(node, ast.Call)),
                       key=lambda c: (c.lineno, c.col_offset, c.end_lineno, c.end_col_offset))
        results: dict[int, list[str]] = {}
        for call in calls:
            result, made = self.step(call, words, results, consts, helpers)
            self.items.update(" ".join([self.command, *item]) for item in made)
            if result is None:
                continue
            results[id(call)] = result
            if call is getattr(stmt, "value", None):
                words.update(dict.fromkeys(targets, result))
        for inner in bodies:
            self.body(inner, words, consts, helpers)

    def step(self, call: ast.Call, words: dict, results: dict, consts: dict,
             helpers: dict) -> tuple[list[str] | None, list[list[str]]]:
        """(the parser words this call returns, or None; the item words it adds)."""
        if isinstance(call.func, ast.Name) and call.func.id in helpers:
            return _helper_step(call, helpers[call.func.id], words, consts)
        if not isinstance(call.func, ast.Attribute):
            return ([], []) if isinstance(call.func, ast.Name) and call.func.id == "ArgumentParser" else (None, [])
        kind, receiver = call.func.attr, call.func.value
        base = words.get(receiver.id) if isinstance(receiver, ast.Name) else results.get(id(receiver))
        if kind == "ArgumentParser":
            return [], []
        name = _name(call, consts)
        if base is None or (kind not in PASS_ON and name is None):
            return None, []
        if kind in PASS_ON:
            return base, []
        if kind == "add_parser":
            return [*base, name], [[*base, name]]
        return None, [[*base, name]] if kind == "add_argument" else []


def command_items(rel: str, tree: ast.Module | None) -> set[str]:
    """The command items of the file at repo path rel (tree: its syntax tree when it is Python)."""
    command = command_name(rel)
    items = {command} if PurePosixPath(rel).parent.name == "bin" else set()
    if tree is None:
        return items
    walk = _Walk(command)
    walk.body(tree.body, {}, {}, {})
    return items | walk.items | dispatch_items(command, tree)
