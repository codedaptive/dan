"""Verbs a file dispatches by hand from a table, as bin/zone-tool's COMMANDS and JOB_VERBS.

A table is a dict literal assigned to a name, all its keys strings and all its values names starting cmd_. Its
keys are verbs. A table whose values all start with `<h>_`, h being another table's handler, gives the verbs
under h's verb (JOB_VERBS' cmd_job_submit under COMMANDS' "job": cmd_job), the longest such h winning. Not seen:
tables built in code, handlers that are not cmd_ names, and verbs read from argv by comparison.
"""
import ast


def _table(node: ast.AST) -> dict[str, str] | None:
    if not (isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict) and node.value.keys):
        return None
    pairs = list(zip(node.value.keys, node.value.values))
    if all(isinstance(k, ast.Constant) and isinstance(k.value, str) and isinstance(v, ast.Name)
           and v.id.startswith("cmd_") for k, v in pairs):
        return {k.value: v.id for k, v in pairs}
    return None


def dispatch_items(command: str, tree: ast.Module) -> set[str]:
    """`<command> <verb ...>` for each table verb of the module tree."""
    tables = [table for table in map(_table, tree.body) if table]
    verb_of = {handler: verb for table in tables for verb, handler in table.items()}

    def parent(table: dict[str, str]) -> str | None:
        heads = [h for h in verb_of if h not in table.values() and all(v.startswith(h + "_") for v in table.values())]
        return max(heads, key=len) if heads else None

    def path(handler: str, depth: int = 0) -> list[str]:
        owner = next(table for table in tables if handler in table.values())
        head = parent(owner)
        above = path(head, depth + 1) if head is not None and depth < len(tables) else []
        return [*above, verb_of[handler]]

    return {" ".join([command, *path(handler)]) for handler in verb_of}
