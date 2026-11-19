"""The branch sweep deletes a v5.4 work order's wo/<zone>/<wo> branch, here and on GitHub, by the landing tool's record
of it (Orc-Moot #3867, #3992, D355). codeteam-land deletes only the local branch when a work order lands or is retired,
and the loop's backup has already mirrored it to GitHub, so the GitHub copies piled up (moot: 228). Real git in a temp
folder: a repo, a bare origin, one worktree, and the land/wo records the landing tool writes.

Goes: a landed work order's GitHub copy at its recorded tip, at an older state of it, rebased with every commit's
patch in the recorded tip, or with integration merged in after it landed (every commit's patch on landing); a retired one's GitHub copy that its archive ref holds (the archive ref goes to GitHub first, since
the backup mirrors branches only). Stays: a copy with a commit beyond what landed, a retired one with no archive ref or
whose archive push fails, an open work order, one checked out in a worktree, and one with no record and its own commit.
A copy with no record that only an archived landing holds (refs/archive/landing*, kept before a history rewrite) goes:
landing's own history no longer reaches it (Orc-Moot #3996, D357).
A GitHub that cannot be read is said, and a delete GitHub refuses keeps the branch and is not counted (Orc-Moot #4248,
D446).
"""
import contextlib
import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from quiet_seed import quiet_seed

ROOT = Path(__file__).resolve().parents[2]
G = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]


def load():
    os.environ.pop("SSH_AUTH_SOCK", None)
    sys.dont_write_bytecode = True
    loader = importlib.machinery.SourceFileLoader("codeteam_sweep", str(ROOT / "bin" / "codeteam"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class FakeTeam:
    def __init__(self, repo, root):
        self.base, self.exchange, self.integration = "main", "integration", "integration"
        self.lab, self.prefix, self.product, self.target, self.backup = False, "lane/", "p", "integration", True
        self.m = {"land": {"enabled": True}}
        self.repo, self.root = repo, root


def git(repo, *a):
    return subprocess.run([*G, "-C", str(repo), *a], capture_output=True, text=True, check=True).stdout.strip()


def refs(repo, prefix):
    return set(git(repo, "for-each-ref", "--format=%(refname:short)", prefix).split())


class History:
    """A git fast-import stream. Each commit carries its whole tree, so a merge's tree is written out: the side merged
    in wins every file, which is git's own merge here (no case changes a file on both sides; clean_merge compares)."""

    def __init__(self):
        self.lines, self.trees = [], {}
        self.start = int(time.time()) - 3600

    def commit(self, files, message, *parents):
        mark = len(self.trees) + 1
        self.trees[mark] = files
        self.lines += ["commit refs/heads/main", f"mark :{mark}", f"committer t <t@t> {self.start + mark} +0000",
                       f"data {len(message)}", message]
        self.lines += [f"from :{parents[0]}", *(f"merge :{p}" for p in parents[1:])] if parents else []
        self.lines.append("deleteall")
        for path, text in sorted(files.items()):
            self.lines += [f"M 100644 inline {path}", f"data {len(text)}", text]
        return mark

    def add(self, parent, branch, name, text):
        """One commit on `branch` writing `name`, after `parent`."""
        return self.commit({**self.trees[parent], name: text}, f"{branch}: {name}", parent)

    def merge(self, into, other, message):
        return self.commit({**self.trees[into], **self.trees[other]}, message, into, other)

    def write(self, repo, refs):
        """Import every commit, point each ref at its mark, and return each mark's commit id."""
        marks = Path(repo) / ".git" / "seed-marks"
        stream = [*self.lines, *(f"reset {ref}\nfrom :{mark}" for ref, mark in refs.items())]
        subprocess.run([*G, "-C", str(repo), "fast-import", "--quiet", f"--export-marks={marks}"],
                       input="\n".join(stream) + "\n", capture_output=True, text=True, check=True)
        ids = {int(mark[1:]): sha for mark, sha in (line.split() for line in marks.read_text().splitlines())}
        marks.unlink()
        return ids


def record(wo_dir, wo, kind, tip):
    name = f"{wo}.{kind}.json" if kind else f"{wo}.json"
    (wo_dir / name).write_text(json.dumps({"wo": wo, "branch": f"wo/A/{wo}", "tip": tip}))


def build(d):
    """The repo and origin; each case's branch is pushed to GitHub, then handled as the landing tool would. One git
    fast-import writes the history and one push gives GitHub its copies: a git call per step is 173 calls, 20 s on a
    quiet machine."""
    origin, repo, root = d / "origin.git", d / "repo", d / "team"
    wo_dir = root / "land" / "wo"
    wo_dir.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    quiet_seed(origin, bare=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    quiet_seed(repo)
    h = History()
    base = h.commit({}, "base")
    pushed = {"main": base, "integration": base, "landing": base}     # GitHub's copy of each branch
    landed, retired = {}, {}                                            # each work order's recorded tip

    def land(wo, landing, tip):
        landed[wo] = tip
        return h.merge(landing, tip, f"Merge {wo} into landing")

    # landed at its recorded tip
    pushed["wo/A/landed"] = h.add(base, "wo/A/landed", "landed.txt", "1")
    landing = land("landed", base, pushed["wo/A/landed"])
    # GitHub holds an older state of the landed tip
    pushed["wo/A/older"] = h.add(base, "wo/A/older", "older.txt", "1")
    landing = land("older", landing, h.add(pushed["wo/A/older"], "wo/A/older", "older.txt", "2"))
    # GitHub holds the copy from before a rebase; the rebased copy landed, so every patch is on landing
    pushed["wo/A/rebased"] = h.add(base, "wo/A/rebased", "rebased.txt", "1")
    main = h.add(base, "main", "main.txt", "moved on")
    landing = land("rebased", landing, h.add(main, "wo/A/rebased", "rebased.txt", "1"))
    # landed, then integration merged in: the commits beyond the recorded tip are on landing already
    t = h.add(base, "wo/A/remerged", "remerged.txt", "1")
    landing = land("remerged", landing, t)
    main = h.add(main, "main", "main.txt", "moved on again")
    landing = h.merge(landing, main, "Merge branch 'main' into landing")
    pushed["wo/A/remerged"] = h.merge(t, main, "Merge branch 'main' into wo/A/remerged")
    # landed as a squash (as codeteam-land lands), then integration merged in: its own commits never match landing one
    # by one (`git cherry`), and every commit outside the recorded tip and landing is a clean merge (#3996, D359)
    t = h.add(base, "wo/A/squashed", "squashed.txt", "1")
    t = landed["squashed"] = h.add(t, "wo/A/squashed", "squashed.txt", "2")
    landing = h.commit({**h.trees[landing], "squashed.txt": "2"}, "squashed (A)", landing)
    main = h.add(main, "main", "main.txt", "moved on a third time")
    landing = h.merge(landing, main, "Merge branch 'main' into landing")
    pushed["wo/A/squashed"] = h.merge(t, main, "Merge branch 'main' into wo/A/squashed")
    # landed, then one more commit pushed that never landed
    t = h.add(base, "wo/A/beyond", "beyond.txt", "1")
    landing = land("beyond", landing, t)
    pushed["wo/A/beyond"] = h.add(t, "wo/A/beyond", "beyond.txt", "2")
    # retired: wo-retire kept the tip as refs/archive/wo/<wo> (not for noarchive)
    for wo in ("retired", "noarchive", "reject"):
        retired[wo] = pushed[f"wo/A/{wo}"] = h.add(base, f"wo/A/{wo}", f"{wo}.txt", "1")
    # open: still being worked on
    pushed["wo/A/open"] = h.add(base, "wo/A/open", "open.txt", "1")
    # landed, but its tree is still checked out
    pushed["wo/A/busy"] = h.add(base, "wo/A/busy", "busy.txt", "1")
    landing = land("busy", landing, pushed["wo/A/busy"])
    # no record, landed before landing's history was rewritten: only the archived copy of landing holds it
    pushed["wo/A/prerewrite"] = h.add(base, "wo/A/prerewrite", "prerewrite.txt", "1")
    old_landing = h.merge(landing, pushed["wo/A/prerewrite"], "Merge prerewrite into landing")
    # GitHub only, no record, a commit of its own
    pushed["wo/A/norecord"] = h.add(base, "wo/A/norecord", "norecord.txt", "1")
    # The landing tool deleted the local branch of what landed or was retired: only open and busy stay here.
    ids = h.write(repo, {
        "refs/heads/main": main, "refs/heads/integration": base, "refs/heads/landing": landing,
        "refs/heads/wo/A/open": pushed["wo/A/open"], "refs/heads/wo/A/busy": pushed["wo/A/busy"],
        "refs/archive/wo/retired": retired["retired"], "refs/archive/wo/reject": retired["reject"],
        "refs/archive/landing-before-rewrite": old_landing})
    git(repo, "read-tree", "-m", "-u", "HEAD")
    git(repo, "remote", "add", "origin", str(origin))
    git(repo, "push", "-q", "origin", *(f"{ids[mark]}:refs/heads/{branch}" for branch, mark in pushed.items()))
    hook = origin / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\nif grep -q refs/archive/wo/reject; then echo refused >&2; exit 1; fi\nexit 0\n")
    hook.chmod(0o755)
    for wo, tip in landed.items():
        record(wo_dir, wo, "landed", ids[tip])
    for wo, tip in retired.items():
        record(wo_dir, wo, "retired", ids[tip])
    record(wo_dir, "open", "", ids[pushed["wo/A/open"]])
    # Register the checked-out busy work order only after copying: Git records absolute paths.
    return origin, repo, root


def environment(home: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_")) and key != "SSH_AUTH_SOCK"}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    return env


SEED = tempfile.TemporaryDirectory(prefix="sweep-branches-seed-", dir=ROOT)
SEED_ROOT = Path(SEED.name) / "seed"
(SEED_ROOT / "home").mkdir(parents=True)
with patch.dict(os.environ, environment(SEED_ROOT / "home"), clear=True):
    build(SEED_ROOT)
    ct = load()


@contextlib.contextmanager
def fixture():
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as folder:
        root = Path(folder) / "fixture"
        shutil.copytree(SEED_ROOT, root)
        origin, repo, team_root = root / "origin.git", root / "repo", root / "team"
        with patch.dict(os.environ, environment(root / "home"), clear=True):
            git(repo, "remote", "set-url", "origin", str(origin))
            git(repo, "worktree", "add", "-q", str(root / "busy-tree"), "wo/A/busy")
            yield origin, repo, team_root


GONE = {"wo/A/landed", "wo/A/older", "wo/A/rebased", "wo/A/remerged", "wo/A/squashed", "wo/A/retired",
        "wo/A/prerewrite"}
KEPT = {"wo/A/beyond", "wo/A/noarchive", "wo/A/reject", "wo/A/open", "wo/A/busy", "wo/A/norecord"}


def test_wo_branches_go_by_the_landing_record_and_the_rest_stay():
    with fixture() as (origin, repo, root):
        team = {"lanes": {"A": {}}}
        before = refs(origin, "refs/heads")
        assert GONE | KEPT <= before, before

        # dry run: says what would go (the refused archive push is not tried), deletes nothing
        assert ct.sweep_landed_branches(FakeTeam(repo, root), team, dry_run=True) == len(GONE) + 1
        assert refs(origin, "refs/heads") == before
        assert not git(origin, "for-each-ref", "refs/archive")

        n = ct.sweep_landed_branches(FakeTeam(repo, root), team, dry_run=False)
        remote = refs(origin, "refs/heads")
        local = refs(repo, "refs/heads")
        assert not (GONE & remote), GONE & remote
        assert KEPT <= remote, KEPT - remote
        assert {"wo/A/open", "wo/A/busy"} <= local, local
        assert {"main", "integration", "landing"} <= remote
        # the retired work's one off-machine copy moved from a branch to its archive ref
        assert git(origin, "rev-parse", "refs/archive/wo/retired") == git(repo, "rev-parse", "refs/archive/wo/retired")
        assert git(origin, "for-each-ref", "--format=%(refname)", "refs/archive").split() == ["refs/archive/wo/retired"]
        assert n == len(GONE)

        # a second sweep finds nothing more
        assert ct.sweep_landed_branches(FakeTeam(repo, root), team, dry_run=False) == 0


def sweep_output(ct, repo, root):
    """The sweep's count and what it printed."""
    import contextlib
    import io
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        n = ct.sweep_landed_branches(FakeTeam(repo, root), {"lanes": {"A": {}}}, dry_run=False)
    return n, out.getvalue()


def test_a_github_that_cannot_be_read_is_said_not_taken_for_one_with_nothing_to_delete():
    """Orc-Moot #4248, D446: from 2026-11-13 14:23 the hourly sweep deleted no team's landed branches on GitHub and
    printed nothing, because a failed `git ls-remote` read as an empty GitHub."""
    with fixture() as (origin, repo, root):
        before = refs(origin, "refs/heads")
        git(repo, "remote", "set-url", "origin", str(origin.parent / "unreachable.git"))
        n, said = sweep_output(ct, repo, root)
        assert n == 0, said
        assert "WARN: GitHub branches not read (fatal:" in said and "none deleted there" in said, said
        assert refs(origin, "refs/heads") == before


def test_a_refused_delete_keeps_the_branch_and_is_not_counted():
    """The sweep printed "deleted" whatever `git push --delete` answered (D446)."""
    with fixture() as (origin, repo, root):
        hook = origin / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\nin=$(cat)\n"
                        "if echo \"$in\" | grep -q refs/archive/wo/reject; then echo refused >&2; exit 1; fi\n"
                        "if echo \"$in\" | grep -q 'refs/heads/wo/A/landed$'; then echo protected >&2; exit 1; fi\n"
                        "exit 0\n")
        n, said = sweep_output(ct, repo, root)
        assert "wo/A/landed" in refs(origin, "refs/heads")
        assert "kept wo/A/landed on GitHub: deleting it there failed (! [remote rejected] wo/A/landed" in said, said
        assert "deleted landed branch wo/A/landed" not in said, said
        assert n == len(GONE) - 1, said
        assert not ((GONE - {"wo/A/landed"}) & refs(origin, "refs/heads"))


if __name__ == "__main__":
    test_wo_branches_go_by_the_landing_record_and_the_rest_stay()
    test_a_github_that_cannot_be_read_is_said_not_taken_for_one_with_nothing_to_delete()
    test_a_refused_delete_keeps_the_branch_and_is_not_counted()
    print("all passed")
