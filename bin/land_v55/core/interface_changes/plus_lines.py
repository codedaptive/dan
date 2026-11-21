# plus_lines: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def plus_lines(changed):
    """{path: set of new-side line numbers added or changed} from codegraph blast's `changed`."""
    out_ = {}
    for c in changed:
        out_[c["path"]] = {l["n"] for h in c.get("hunks", []) for l in h.get("lines", []) if l.get("n") and l["sign"] == "+"}
    return out_
