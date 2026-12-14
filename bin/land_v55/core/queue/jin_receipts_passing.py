# jin_receipts_passing: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def jin_receipts_passing(tree: str, files: list[str]) -> set[str]:
    """Of files, those G1's walls let cross as ccjin receipts (SPEC v5.5 §18 step 3, "Check receipts"). Only a path
    validation/jin/<folder>/<name> is considered, for a folder holding an accepted receipt (_accepted): a <stem>.json
    in the tree passes when stem is that receipt; a tests-<h>.txt in the tree passes when that receipt's file names h as
    its tests list or its earlier list (the list a rerun whose test names changed replaced); a <stem>.json or
    tests-<stem>.txt the request removes passes when stem is 16 lowercase hex digits and the commit at the tree's HEAD
    holds any receipt of the same check in that folder, even under a different name. Any other name,
    a deeper path and everything under .jin/ never pass. ccjin is not called when no file has the form
    validation/jin/<folder>/<name>; ccjin not found, or an answer without a checks list, lets nothing pass."""
    from dan.jin.crossing import passing

    def status(root):
        ccjin, _ = find_tool("ccjin")
        if ccjin is None:
            return {}
        try:
            return json.loads(subprocess.run([ccjin, "status", "--json"], cwd=root,
                                             capture_output=True, text=True).stdout)
        except ValueError:
            return {}

    def head_blobs(root, prefix):
        listing = git(root, "ls-tree", "HEAD", prefix, check=False).stdout
        return (path for meta, _, path in (line.partition("\t") for line in listing.splitlines())
                if meta.split()[1:2] == ["blob"])

    return passing(tree, files, status=status, exists=Path.exists, read_text=Path.read_text,
                   matches=lambda parent, pattern: [p for p in parent.glob(pattern) if p.is_file()],
                   head_blobs=head_blobs)
