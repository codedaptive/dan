"""union_paths: the paths whose git merge attribute is union, for codeteam_jj.union_paths."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def union_paths(repo, paths, *, config, run=None) -> tuple:
    """Return the paths whose git merge attribute is union, in the order given; codeteam's rules live in .git/info/attributes (jj only: under ccwuji, Wuji reads merge=union from onto's .gitattributes)."""
    if not paths:
        return ()
    output = host._git(["check-attr", "-z", "merge", "--", *paths], repo, config, run).stdout
    # -z prints "path\0merge\0value\0" per path (jj-land-publish-hand1.log:21); the last NUL leaves one empty field.
    fields = output.split("\0")
    triples = fields[:-1]
    if fields[-1] or len(triples) % 3 or any(attribute != "merge" for attribute in triples[1::3]):
        raise host.JjError(f"cannot read git check-attr output {output!r}")
    union = {path for path, value in zip(triples[0::3], triples[2::3]) if value == "union"}
    return tuple(path for path in paths if path in union)
