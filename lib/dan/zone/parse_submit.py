"""Parse `job submit` options, keeping the forwarded zone-tool test flags in the order given."""
from dan.zone.usage_error import usage_error
from dan.zone.wait_seconds import wait_seconds

CLASSES = ("land", "full", "post", "pre", "dev")


def parse_submit(args, *, ports):
    """Parse `job submit` options, keeping the forwarded zone-tool test flags in the order given."""
    o = {"class": "dev", "wait": None, "flags": [], "key": "", "salt": "", "scope": None, "cached": False,
         "single": False, "cmd": None}
    it = iter(args)
    def collect():
        for a in it:
            if a == "--class":
                o["class"] = next(it)
            elif a == "--wait":
                o["wait"] = wait_seconds(next(it), ports=ports)
            elif a in ("--cached", "--single"):
                o["flags"].append(a)
                o[a[2:]] = True
            elif a.startswith("--timeout="):
                o["flags"].append(a)
            elif a == "--timeout":
                o["flags"] += [a, next(it)]
            elif a in ("--key", "--salt", "--scope"):
                v = next(it)
                o["flags"] += [a, v]
                o[a[2:]] = " ".join(v.split()) if a == "--key" else v
            elif a == "--":
                o["cmd"] = list(it)
            else:
                usage_error(f"zone-tool job submit: unknown option {a}")
    try:
        collect()
    except (StopIteration, ValueError):
        usage_error("zone-tool job submit: an option is missing its value")
    if not o["cmd"] or o["class"] not in CLASSES:
        usage_error("usage: zone-tool job submit --class land|full|post|pre|dev [--wait SECONDS|auto] [--key T] [--salt T] "
                    "[--scope DIR] [--timeout S] [--cached] [--single] -- <command>")
    return o
