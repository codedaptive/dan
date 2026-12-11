# tree_receipts: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def tree_receipts(clone: Path, C: str) -> dict[str, bytes]:
    """{path: content} for every file under validation/jin/ in commit C's tree, read from git in clone (ls-tree, then
    show for each): the tested commit's side of G9's receipts file set, in receipt_files' form, so receipts_file_set
    compares it with the clone's disk after the run (SPEC-tatertot-stage5 §2, "A receipts file set")."""
    names = git(clone, "ls-tree", "-r", "-z", "--name-only", C, "--", "validation/jin").stdout.split("\0")
    return {name: subprocess.run(["git", "-C", str(clone), "show", f"{C}:{name}"], capture_output=True,
                                 check=True).stdout
            for name in names if name}
