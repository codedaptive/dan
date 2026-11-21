"""The record and state file names a lane's code writes or reads: literal basenames ending .json .jsonl .db .log."""
import ast
import re
from pathlib import PurePosixPath

RECORD = re.compile(r"\w[\w.-]*\.(?:json|jsonl|db|log)")
WORD = re.compile(r"[\w.-]+")


def record_items(tree: ast.Module | None, shell_text: str | None) -> set[str]:
    """From a Python tree, each string constant whose last path part is such a name (a name built at run time,
    as in f"{lane}.json", is not seen); from a shell script's text, each such word."""
    if tree is not None:
        names = (PurePosixPath(node.value).name for node in ast.walk(tree)
                 if isinstance(node, ast.Constant) and isinstance(node.value, str))
    else:
        names = WORD.findall(shell_text or "")
    return {name for name in names if RECORD.fullmatch(name)}
