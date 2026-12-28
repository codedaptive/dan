import re


def interpreter_family(cmd: str) -> str:
    if re.fullmatch(r"python[23](?:\.\d+)?", cmd):
        return "python"
    if re.fullmatch(r"perl5\.\d+\.\d+", cmd):
        return "perl"
    return "node" if cmd == "nodejs" else cmd
