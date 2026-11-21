# duplicate_rulings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def duplicate_rulings(tree):
    """Ruling numbers that head two entries of a RULINGS.md (R-21: the register is not union-merged, and a number is
    never used twice). An entry is a Markdown heading that starts with its number: '## R-12. ...'."""
    found = []
    for f in Path(tree).glob("**/DECISIONS.md"):       # the union-merged decision logs: '249. **...' entries (Kong F-2)
        if any(x in f.parts for x in (".git", "node_modules", "target", ".build", "_public")):
            continue
        try:
            nums = re.findall(r"^(\d+)\. \*\*", f.read_text(errors="replace"), re.M)
        except OSError:
            continue
        found += [f"{n} ({f.relative_to(tree)})" for n in sorted({n for n in nums if nums.count(n) > 1}, key=int)]
    for f in Path(tree).glob("**/RULINGS.md"):
        if any(x in f.parts for x in (".git", "node_modules", "target", ".build", "_public")):
            continue
        try:
            nums = re.findall(r"^#+\s*\**R-(\d+)\b", f.read_text(errors="replace"), re.M)
        except OSError:
            continue
        found += [f"R-{n} ({f.relative_to(tree)})" for n in sorted({n for n in nums if nums.count(n) > 1}, key=int)]
    return found
