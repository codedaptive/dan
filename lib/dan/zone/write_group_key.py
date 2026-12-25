def write_group_key(o, key):
    o["key"] = key
    flags = o["flags"]
    positions = iter(range(len(flags)))
    found = False
    for i in positions:
        if flags[i] == "--key":
            flags[next(positions)] = key
            found = True
        elif flags[i] in ("--scope", "--salt", "--timeout"):
            next(positions)
    if not found:
        flags.extend(["--key", key])
