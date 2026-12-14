from dan.hooks.zone_guard.package_words import package_words


def _after(cmd, args, word):
    """The words of args after the first `word` that package_words reads as a candidate subcommand (its `early`)."""
    for k, w in enumerate(args):
        if w == word and word in package_words([cmd, *args[:k + 1]])[3]:
            return args[k + 1:]
    return []


def _scripts(cmd, rest):
    """The candidate scripts of the words rest after run: package_words' `early`, else the word after a bare `--`."""
    sub, _, _, early = package_words([cmd, *rest])
    if sub or "--" not in rest:
        return early
    k = rest.index("--")
    return rest[k + 1:k + 2]


def _is_test(name):
    return name == "test" or name.startswith("test:")


def package_script(cmd: str, args: list[str]) -> str | None:
    """The label of the test run the package manager cmd (npm, pnpm, yarn or bun, a basename) makes with its
    arguments args, read through package_words: `<cmd> test` when test is among the candidate subcommands (its
    `early`, so an unknown flag that may take the next word as its value never hides it), `<cmd> run <script>` (or
    run-script) when a candidate script after run is test or test:<x> (the script also after a bare `--` that ends
    run's options), and for yarn `workspace <pkg>` the label of the words after the package; after a bare `--`
    that comes before any subcommand, the label of the words after it; None otherwise."""
    sub, _, _, early = package_words([cmd, *args])
    if not sub and "--" in args:
        return package_script(cmd, args[args.index("--") + 1:])
    if "test" in early:
        return f"{cmd} test"
    for run in ("run", "run-script"):
        if run in early:
            hit = next(filter(_is_test, _scripts(cmd, _after(cmd, args, run))), None)
            return f"{cmd} {run} {hit}" if hit else None
    if cmd == "yarn" and sub == "workspace":
        rest = _after(cmd, args, sub)
        pkg = package_words([cmd, *rest])[0]
        return package_script(cmd, _after(cmd, rest, pkg)) if pkg else None
    return None
