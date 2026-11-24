def zone_bookmark_words(args, value_options):
    """jj's words from the command word on, without the global options that take a value (and their values:
    --opt value, --opt=value, -R<path>); jj takes them anywhere, so every word is looked at. Words from `--` on are
    kept as they are. jj loads no command aliases from --config or --config-file, so the command word is jj's own."""
    out, i = [], 0
    while i < len(args):
        a = args[i]
        if a == "--":
            out += args[i:]
            break
        if a in value_options:
            i += 2
            continue
        if a.partition("=")[0] not in value_options and not (a.startswith("-R") and len(a) > 2):
            out.append(a)
        i += 1
    start = next((n for n, w in enumerate(out) if not w.startswith("-")), len(out))
    return out[start:]
