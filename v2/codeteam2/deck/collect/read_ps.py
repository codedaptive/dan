"""read_ps: the processes of a `ps -axo pid,etime,args` listing."""
from .parse_etime import parse_etime


def read_ps(text):
    """pid -> {etime_s, args} from `ps -axo pid,etime,args`; the header and lines that do not parse are skipped."""
    out = {}
    for line in text.splitlines():
        parts = line.split(None, 2)
        if len(parts) < 2 or not parts[0].isdigit():
            continue
        try:
            out[int(parts[0])] = {"etime_s": parse_etime(parts[1]), "args": parts[2] if len(parts) > 2 else ""}
        except ValueError:
            continue
    return out
