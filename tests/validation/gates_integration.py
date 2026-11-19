"""Whether a test file gates its tests on group integration: integration-rerun's coverage check asks this of every
.py and .sh in the repo.

A .py gates when its code compares CODETEAM_TEST_GROUP with "integration" (GATE). A string literal that holds the
whole comparison is test data, not the file's own gate (validation#19 at 094e2bb3: production's ZUT
tests/unit/test_codeteam_test_moves.py passes gate lines to the code it tests as strings), so such literals are left
out before the search; a real gate in the same file still counts (Kong, rerun-gate-data#1). A .sh gates when it reads
${CODETEAM_TEST_GROUP:-...} (SH_GATE). validate-suite runs every .py here as a script; this one does nothing then.
"""
from __future__ import annotations

import io
import re
import tokenize

GATE = re.compile(r"CODETEAM_TEST_GROUP[^\n]{0,40}[!=]=\s*[\"']integration[\"']")
SH_GATE = re.compile(r"\$\{CODETEAM_TEST_GROUP:-")


def _code_without_quoted_gates(text: str) -> str:
    """text with every string literal that itself matches GATE replaced by an empty one; text unchanged when it does
    not tokenize, so a file the tokenizer cannot read is judged on its whole text."""
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, SyntaxError):
        return text
    for tok in tokens:
        if tok.type == tokenize.STRING and GATE.search(tok.string):
            text = text.replace(tok.string, '""')
    return text


def gates_integration(name: str, text: str) -> bool:
    """Whether the file named name, holding text, gates tests on group integration."""
    if name.endswith(".sh"):
        return bool(SH_GATE.search(text))
    if name.endswith(".py"):
        return bool(GATE.search(_code_without_quoted_gates(text)))
    return False
