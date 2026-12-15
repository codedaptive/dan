"""Resolve Git revisions and Wuji change prefixes, including request squashes."""
import re

from dan.model.errors import JjError
from dan.paths.landing import receipt_path

_CHANGE_ID = re.compile(r"[k-z]+")


def commit_of(self, repo, revision) -> str:
    """A promotion must name a Git commit. Bare @ means the working copy here."""
    return "" if revision == "@" else self.git.verified_commit(repo, revision)


def squash_by_change(self, cwd, prefix) -> tuple[str, str, str]:
    """Return (zone, change, commit) for the unique Wuji-Change-Id prefix match at
    refs/wuji/squash/* or refs/wuji/request-squash/*/*; otherwise raise JjError."""
    found = set()
    for ref, commit, change in self.git.squash_refs(cwd):
        if change.strip().startswith(prefix):
            zone = ref.split("/", 4)[3]
            found.add((zone, change.strip(), commit))
    if len(found) != 1:
        raise JjError(f"change {prefix} names {len(found)} squashes at refs/wuji/squash/, not one")
    return found.pop()


def resolve_revision(self, cwd, revision) -> tuple[str, str]:
    """Return (change, commit) for a Wuji change prefix at refs/wuji/squash/* or
    refs/wuji/request-squash/*/*, or a git revision. Each trailing '-' selects a parent;
    @- is HEAD. A commit without a Wuji-Change-Id uses its own ID as the change."""
    if not revision:
        raise ValueError("a revision is required")
    base = revision.rstrip("-") or revision
    parents = len(revision) - len(base)
    if revision == "@":
        raise JjError(f"revision {revision}: @ (the working copy) has no commit; @- is HEAD")
    if _CHANGE_ID.fullmatch(base):
        _, change, commit = self.squash_by_change(cwd, base)
        if not parents:
            return change, commit
        base = commit
    elif base == "@":
        base, parents = "HEAD", parents - 1
    commit = self.git.revision(cwd, f"{base}{'^' * parents}^{{commit}}", verify=True)
    change = self.git.trailer(cwd, commit, "Wuji-Change-Id")
    return change or commit, commit


_COMMIT_ID = re.compile(r"[0-9a-f]+")


def current_commit(self, repo, revision, *, retry="fix-folder") -> tuple[str, str]:
    """Return (change, commit) for revision, a change ID (or a prefix of one) or a commit ID. Refuses with ValueError
    a revision that is neither ID, before any call.

    A change ID selects a unique squash at refs/wuji/squash/* or refs/wuji/request-squash/*/*.
    A commit ID selects that commit and its Wuji-Change-Id, falling back to its own ID.
    A failed lookup raises JjError. retry is unused."""
    if not _CHANGE_ID.fullmatch(revision) and not _COMMIT_ID.fullmatch(revision):
        raise ValueError(f"{revision!r} is neither a change ID nor a commit ID")
    return self.resolve_revision(repo, revision)


def fix_diff(self, cwd, reviewed, fix) -> str:
    """Return `git diff reviewed <commit>`, with fix's commit from resolve_revision. A failing git raises JjError."""
    if not reviewed or not fix:
        raise ValueError("a reviewed commit and a fix revision are required")
    return self.git.diff_text(cwd, reviewed, self.resolve_revision(cwd, fix)[1])


def show(self, cwd, change_id, *, approved=None) -> str:
    """Show a commit, or list and diff every path changed since approval on the same base.

    Across a move, compare the patches so unrelated changes on the new base stay out of the review.
    """
    if not change_id:
        raise ValueError("a change ID is required")
    commit = self.resolve_revision(cwd, change_id)[1]
    if approved is None:
        return self.git.show_commit(cwd, commit)
    parent, approved_parent = self.git.parent_and_base(cwd, commit, f"{approved}^")
    if parent != approved_parent:
        return "\n".join(self.wuji.rereview(cwd, approved, commit)["lines"])

    # Range-diff can omit paths. Read both sides of renames independently of the patch format.
    work, receipts = [], []
    for path in self.git.changed_paths(cwd, approved, commit):
        group = receipts if receipt_path(path) else work
        group.append("  " + (path if path.isprintable() else repr(path)))
    listing = []
    for heading, paths in (("Changed files:", work), ("Receipts:", receipts)):
        if paths:
            listing.extend([heading, *paths])
    if not listing:
        return ""
    patch = self.git.patch(cwd, approved, commit).decode(errors="replace")
    return "\n".join(listing) + "\n\n" + patch


def unchanged_since(self, cwd, change_id, approved) -> bool:
    """True if the change holds the same diff as the approved commit, so its approval stands (settled S-3).

    The change's commit comes from resolve_revision and `ccwuji rereview <approved> <commit>` decides, by its
    same_patch."""
    if not change_id:
        raise ValueError("a change ID is required")
    if not approved:
        raise ValueError("an approved commit ID is required")
    commit = self.resolve_revision(cwd, change_id)[1]
    return self.wuji.rereview(cwd, approved, commit)["same_patch"]


def squash_out(self, repo, zone_folder, origin, zone) -> str | None:
    """Return the change ID of the zone's squash out, or None; zone is the zone bookmark name ("zone/<zone>" from codeteam-land).

    The squash out is refs/wuji/squash/<zone> in repo, which ccwuji keeps until the squash is published or withdrawn,
    and its change ID is that commit's Wuji-Change-Id trailer; zone_folder and origin are not used. Takes no lock: a
    caller acting on the answer holds zit_lock(repo, zone) around both, since the flock is not re-entrant.
    """
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    # ccwuji names a zone without the "zone/" its branch carries; a missing ref lists nothing.
    ref = f"refs/wuji/squash/{zone.removeprefix('zone/')}"
    return self.git.ref_change(repo, ref) or None


def file_list(self, repo, rev, *, filesets=()) -> list[str]:
    """Return the paths rev holds, in the order `git ls-tree -r --name-only -z` lists them, each as written in the
    revision (with -z git does not quote unusual paths). A failing git raises JjError. There is no fileset read, so
    any filesets given raise JjError before any process starts."""
    if filesets:
        raise JjError(f"file_list {rev} with filesets {list(filesets)}: ccwuji has no fileset read")
    return self.git.tree_names(repo, rev)
