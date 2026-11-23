def zone_ref(word: str) -> bool:
    """True when the ref or refspec `word` names a zone branch: read case-insensitively, without a leading `+`
    (a forced refspec), its destination (the part after the last `:`), and without a `refs/heads/` or `heads/`
    prefix, what is left starts with `zone/`. `zone-x` and `notzone/x` are not zone refs."""
    name = word.removeprefix("+").rpartition(":")[2].lower()
    for prefix in ("refs/heads/", "heads/"):
        if name.startswith(prefix):
            name = name[len(prefix):]
            break
    return name.startswith("zone/")
