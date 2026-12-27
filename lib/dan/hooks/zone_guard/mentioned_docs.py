import os
import re

from dan.hooks.zone_guard.names_protected_doc import names_protected_doc

PROTECTED_PREFIXES = ("SPEC", "INTERFACE")
_BREAKS = re.compile(r"""[\s'"`<>|;&()=,\[\]{}:]+""")


def mentioned_docs(text: str) -> list[str]:
    return [word for word in _BREAKS.split(text)
            if names_protected_doc(os.path.basename(word), PROTECTED_PREFIXES)]
