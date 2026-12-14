"""Program wiring supplies a Proc and the caller's Git environment, including any temporary index."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

from dan.model.errors import FileError, GitError, ProcessError

if TYPE_CHECKING:
    from dan.ports.files import Files
    from dan.ports.proc import Proc


def _fields(data):
    return data.decode(errors="surrogateescape").removesuffix("\0").split("\0") if data else []


def _entry(mode, oid):
    from dan.model.git import Entry
    if mode == "000000":
        return None
    return Entry(mode, "commit" if mode == "160000" else "blob", oid)


class GitAdapter:
    def __init__(self, proc: Proc, files: Files, *, env, executable="git", landing=False, guarded=False, session=False):
        self.proc = proc
        self._files = files
        self.executable = executable
        self.env = dict(env)
        if session:
            # Keep the caller's tool order, inserting missing git-lfs search paths beside Homebrew.
            parts = self.env.get("PATH", "").split(":")
            paths = ("/opt/homebrew/bin", "/usr/local/bin")
            missing = [p for p in paths if p not in parts and files.exists(p) and files.info(p).is_dir]
            if missing:
                at = parts.index(paths[0]) + 1 if paths[0] in parts else 0
                self.env["PATH"] = ":".join(parts[:at] + missing + parts[at:])
        if landing:
            self.env["CODETEAM_LAND_TOOL"] = "1"
        self.guarded = guarded

    def _run(self, repo, *args, ok=(0,), stdin=b"", index=None):
        env = self.env
        if self.guarded:
            env = {k: v for k, v in env.items() if not k.startswith("GIT_")}
            env.update(GIT_CEILING_DIRECTORIES=str(Path(repo).absolute().parent), GIT_LITERAL_PATHSPECS="1")
            args = ("--no-optional-locks", *args)
        if index:
            env = dict(env, GIT_INDEX_FILE=index)
        try:
            r = self.proc.run([self.executable, *args], cwd=str(repo), env=env, stdin=stdin)
        except ProcessError as e:
            raise GitError(f"git {args[0]} in {repo}: {e}") from e
        if r.returncode not in ok:
            raise GitError(f"git {' '.join(args[:2])} exited {r.returncode} in {repo}: "
                           f"{r.stderr.decode(errors='replace').strip()}", r.returncode, r.stdout, r.stderr)
        return r

    def _line(self, repo, *args):
        return self._run(repo, *args).text().removesuffix("\n")

    def inside_worktree(self, repo):
        r = self._run(repo, "rev-parse", "--is-inside-work-tree", ok=(0, 128))
        if r.returncode and b"not a git repository" not in r.stderr:
            raise GitError(r.stderr.decode(errors="replace"), r.returncode, r.stdout, r.stderr)
        return r.text().strip() == "true"

    def root(self, repo):
        return self._line(repo, "rev-parse", "--show-toplevel")

    def git_dir(self, repo, *, common=False):
        return self._line(repo, "rev-parse", "--path-format=absolute", "--git-common-dir" if common else "--git-dir")

    def git_path(self, repo, name):
        return self._line(repo, "rev-parse", "--path-format=absolute", "--git-path", name)

    def resolve(self, repo, revision="HEAD", *, short=None):
        mode = "--verify" if short is None else f"--short={short}" if short else "--short"
        return self._line(repo, "rev-parse", mode, "--end-of-options", revision)

    def symbolic_ref(self, repo, ref="HEAD"):
        r = self._run(repo, "symbolic-ref", "-q", ref, ok=(0, 1))
        return r.text().strip() or None

    def object_type(self, repo, revision):
        return self._line(repo, "cat-file", "-t", revision)

    def blob(self, repo, revision):
        return self._run(repo, "cat-file", "blob", revision).stdout

    def tree(self, repo, revision, *, recursive=True, paths=(), directories=False):
        from dan.model.git import Entry
        options = (["-r"] if recursive else []) + (["-d"] if directories else [])
        data = self._run(repo, "ls-tree", "-z", *options, revision, "--", *paths)
        result = {}
        for row in _fields(data.stdout):
            meta, name = row.split("\t", 1)
            result[name] = Entry(*meta.split())
        return result

    def short_heads(self, repo, prefix):
        return self._line(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads/" + prefix).split()

    def refs(self, repo, prefixes=(), *, merged=None):
        options = [f"--merged={merged}"] if merged else []
        rows = self._line(repo, "for-each-ref", "--format=%(refname) %(objectname)", *options, *prefixes)
        return dict(row.split() for row in rows.splitlines())

    def stashes(self, repo):
        return self._line(repo, "stash", "list", "--format=%H").splitlines()

    def valid_branch(self, repo, name):
        return self._run(repo, "check-ref-format", "--branch", name, ok=(0, 128)).returncode == 0

    def create_branch(self, repo, name, start):
        self._run(repo, "branch", "--", name, start)

    def delete_branch(self, repo, name):
        self._run(repo, "branch", "-D", "--", name)

    def update_ref(self, repo, ref, target, *, expected=None, reason=""):
        options = ["-m", reason] if reason else []
        change = ["-d", ref] if target is None else [ref, target]
        self._run(repo, "update-ref", *options, *change, *([] if expected is None else [expected]))

    def drop_origin_refs(self, repo):
        refs = self.refs(repo, ("refs/remotes/origin/",))
        if refs:
            data = "".join(f"delete {ref}\n" for ref in refs).encode()
            self._run(repo, "update-ref", "--no-deref", "--stdin", stdin=data)

    def is_ancestor(self, repo, older, newer):
        return self._run(repo, "merge-base", "--is-ancestor", older, newer, ok=(0, 1)).returncode == 0

    def merge_bases(self, repo, left, right, *, first=False):
        options = () if first else ("--all",)
        return self._run(repo, "merge-base", *options, left, right, ok=(0, 1)).text().splitlines()

    def independent(self, repo, revisions):
        return self._line(repo, "merge-base", "--independent", *revisions).splitlines()

    def log(self, repo, tips=("HEAD",), *, exclude=(), first_parent=False, merges=None, reverse=False,
            limit=None, since=None, grep=None, ignore_missing=False):
        from dan.model.git import Commit
        options = [flag for flag, enabled in (("--first-parent", first_parent), ("--reverse", reverse),
                   ("--ignore-missing", ignore_missing), ("--merges", merges is True), ("--no-merges", merges is False))
                   if enabled]
        if limit is not None:
            options.append(f"--max-count={limit}")
        if since is not None:
            options.append(f"--since=@{since}")
        if grep is not None:
            options.append(f"--grep={grep}")
        data = self._run(repo, "log", "-z", "--format=%H%x00%T%x00%P%x00%ct%x00%an%x00%B%x00%ae%x00%(trailers:unfold,only)",
                         *options, *tips, "--not", *exclude, "--")
        fields = iter(_fields(data.stdout))
        return [Commit(oid, tree, tuple(parents.split()), int(at), author, body, email, tuple(trailers.splitlines()))
                for oid, tree, parents, at, author, body, email, trailers in zip(*[fields] * 8, strict=True)]

    def count_since(self, repo, base):
        # Patrol polls every open tree. Do not walk both sides of a diverged history.
        return int(self._line(repo, "rev-list", "--count", f"{base}..HEAD").strip() or 0)

    def tip_time(self, repo):
        value = self._line(repo, "log", "-1", "--format=%ct").strip()
        return float(value) if value else None

    def touched_paths(self, repo, *, exclude):
        output = self._run(repo, "log", "-z", "--name-only", "--format=", "HEAD", "--not", *exclude, "--")
        return sorted(set(_fields(output.stdout)) - {""})

    def divergence(self, repo, left, right):
        a, b = self._line(repo, "rev-list", "--left-right", "--count", f"{left}...{right}").split()
        return int(a), int(b)

    def unmatched_commits(self, repo, upstream, tip):
        rows = self._line(repo, "cherry", upstream, tip)
        return [row[2:] for row in rows.splitlines() if row.startswith("+ ")]

    def show_commit(self, repo, revision):
        return self._run(repo, "show", revision).text()

    def merge_edits(self, repo, revision):
        return _fields(self._run(repo, "diff-tree", "-c", "--no-commit-id", "--name-only", "-r", "-z", revision).stdout)

    def changed_paths(self, repo, base="HEAD", head=None, *, paths=(), staged=False):
        options = ["--cached"] if staged else []
        return _fields(self._run(repo, "diff", "--name-only", "-z", "--no-renames", "--no-ext-diff", "--no-relative",
                                 *options, base, *([head] if head else []), "--", *paths).stdout)

    def changes(self, repo, base, head, *, detect_moves=False):
        from dan.model.git import Change
        data = self._run(repo, "diff", "--raw", "-z", "--no-abbrev", "-M100%" if detect_moves else "--no-renames",
                         base, head)
        fields = iter(_fields(data.stdout))
        changes = []
        for meta in fields:
            old, new, a, b, status = meta[1:].split()
            source = next(fields) if status.startswith("R") else None
            changes.append(Change(next(fields), status, _entry(old, a), _entry(new, b), source))
        return changes

    def patch(self, repo, base, head=None, *, paths=(), context=3, binary=False):
        options = ["--binary", "--no-textconv"] if binary else []
        return self._run(repo, "diff", "--no-ext-diff", "--no-color", "--no-relative", f"-U{context}",
                         *options, base, *([head] if head else []), "--", *paths).stdout

    def untracked_patch(self, repo, path):
        return self._run(repo, "diff", "--binary", "--no-index", "--", "/dev/null", path, ok=(0, 1)).stdout

    @contextmanager
    def _index(self):
        try:
            folder = self._files.temporary_folder()
            try:
                yield str(Path(folder) / "index")
            finally:
                self._files.discard_folder(folder)
        except FileError as error:
            raise GitError(str(error)) from error

    def patch_present(self, repo, revision, patch):
        with self._index() as index:
            self._run(repo, "read-tree", revision, index=index)
            return self._run(repo, "apply", "--cached", "--check", "-R", "-", stdin=patch,
                             index=index, ok=(0, 1)).returncode == 0

    def matching_files(self, repo, pattern, *, revision=None, paths=()):
        data = self._run(repo, "grep", "-lzE", "-e", pattern, *([revision] if revision else []), "--", *paths, ok=(0, 1))
        return [p.removeprefix(f"{revision}:") if revision else p for p in _fields(data.stdout)]

    def tracks_top(self, repo, top):
        ignored = {"GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS"}
        env = {key: value for key, value in self.env.items() if key not in ignored}
        env["GIT_CEILING_DIRECTORIES"] = str(Path(repo).parent)
        try:
            result = self.proc.run([self.executable, "-C", repo, "ls-files", "--", f":(icase,literal){top}"], env=env)
        except ProcessError as error:
            raise GitError(str(error)) from error
        if result.returncode:
            raise GitError(result.error_text())
        return bool(result.stdout.strip())

    def files(self, repo, *, untracked=False, paths=()):
        options = ["--others", "--exclude-standard"] if untracked else []
        return _fields(self._run(repo, "ls-files", "-z", *options, "--", *paths).stdout)

    def status(self, repo, *, untracked="all"):
        data = self._run(repo, "status", "--porcelain", "-z", "--no-renames", f"--untracked-files={untracked}")
        return {row[3:]: row[:2] for row in _fields(data.stdout)}

    def ignored(self, repo, path):
        return self._run(repo, "check-ignore", "-q", "--", path, ok=(0, 1)).returncode == 0

    def attribute(self, repo, path, name):
        return _fields(self._run(repo, "check-attr", "-z", name, "--", path).stdout)[2]

    def sparse_paths(self, repo):
        if self.config(repo, "core.sparseCheckout") != "true":
            return (".",)
        listing = self._line(repo, "sparse-checkout", "list")
        return tuple(line.strip().removesuffix("/") for line in listing.splitlines() if line.strip())

    def worktrees(self, repo):
        from dan.model.git import Worktree
        data = self._run(repo, "worktree", "list", "--porcelain", "-z").stdout
        trees = []
        for record in data.split(b"\0\0"):
            if record:
                info = {s.partition(" ")[0]: s.partition(" ")[2] for s in _fields(record)}
                trees.append(Worktree(info["worktree"], info.get("HEAD", ""), info.get("branch"),
                                      "locked" in info, "prunable" in info))
        return trees

    def add_worktree(self, repo, path, start, *, branch=None, detached=False, force=False):
        flags = (["--detach"] if detached else []) + (["-f"] if force else []) + (["-b", branch] if branch else [])
        self._run(repo, "worktree", "add", *flags, "--", path, start)

    def remove_worktree(self, repo, path, *, force=0):
        self._run(repo, "worktree", "remove", *(["--force"] * force), "--", path)

    def prune_worktrees(self, repo):
        self._run(repo, "worktree", "prune")

    def checkout(self, repo, revision, *, detached=False, force=False):
        flags = (["--detach"] if detached else []) + (["-f"] if force else [])
        self._run(repo, "checkout", "-q", *flags, revision)

    def stage(self, repo, paths=(), *, tracked_only=False):
        self._run(repo, "add", "-u" if tracked_only else "-A", "--", *paths)

    def restore(self, repo, paths, *, source="HEAD", index_only=False):
        flags = [] if index_only else ["--worktree"]
        self._run(repo, "restore", f"--source={source}", "--staged", *flags, "--", *paths)

    def remove_files(self, repo, paths, *, index_only=False):
        self._run(repo, "rm", "-q", "--cached" if index_only else "-f", "--ignore-unmatch", "--", *paths)

    def clean(self, repo, paths):
        if paths:
            self._run(repo, "clean", "-fd", "--", *paths)

    def snapshot_tree(self, repo, *, tracked_only=False, keep_head=()):
        with self._index() as index:
            real = Path(self.git_path(repo, "index"))
            if self._files.exists(real):
                # Preserve the timestamp Git uses to detect racily clean files.
                self._files.copy_metadata_and_bytes(real, index)
            # An unborn repository has no tracked path matching ".".
            args = ("-u",) if tracked_only else ("-A", "--", ".")
            self._run(repo, "add", *args, index=index)
            if keep_head:
                self._run(repo, "reset", "-q", "HEAD", "--", *keep_head, index=index)
            return self._run(repo, "write-tree", index=index).text().strip()

    def write_tree(self, repo):
        return self._line(repo, "write-tree")

    def read_tree(self, repo, revision):
        self._run(repo, "read-tree", revision)

    def refresh_index(self, repo):
        self._run(repo, "update-index", "-q", "--refresh")

    def commit_tree(self, repo, tree, parents, message):
        args = [item for p in parents for item in ("-p", p)]
        return self._line(repo, "commit-tree", tree, *args, "-m", message)

    def commit(self, repo, message, *, amend=False, allow_empty=False):
        flags = (["--amend"] if amend else []) + (["--allow-empty"] if allow_empty else [])
        self._run(repo, "commit", "-q", *flags, "-m", message)
        return self.resolve(repo)

    def merge_preview(self, repo, left, right):
        r = self._run(repo, "merge-tree", "--write-tree", "--name-only", "-z", left, right, ok=(0, 1))
        # An invalid side can also exit 1. Only an actual conflict writes a tree.
        if not r.stdout:
            raise GitError(r.stderr.decode(errors="replace").strip() or "merge-tree produced no tree",
                           r.returncode, r.stdout, r.stderr)
        tree, *paths = _fields(r.stdout.split(b"\0\0", 1)[0])
        return (None, paths) if r.returncode else (tree, [])

    def merge(self, repo, revision, *, ff_only=False, squash=False):
        flags = (["--ff-only"] if ff_only else []) + (["--squash"] if squash else [])
        self._run(repo, "merge", "--no-edit", *flags, revision)

    def conflicts(self, repo):
        return _fields(self._run(repo, "diff", "--name-only", "-z", "--diff-filter=U").stdout)

    def abort(self, repo, operation):
        if operation not in ("merge", "revert", "cherry-pick"):
            raise GitError("unknown operation")
        self._run(repo, operation, "--abort")

    def reset(self, repo, revision="HEAD", *, keep_local=False):
        self._run(repo, "reset", "-q", "--merge" if keep_local else "--hard", revision)

    def pick(self, repo, revision):
        self._run(repo, "cherry-pick", "--no-commit", revision)

    def revert(self, repo, revision, *, mainline=None):
        self._run(repo, "revert", "--no-edit", *(["-m", str(mainline)] if mainline else []), revision)

    def query_config(self, repo, options, query, env):
        return self.proc.run([self.executable, "-C", repo, *options, "config", *query], env=env)

    def config(self, repo, key, *, overrides=()):
        options = [arg for value in overrides for arg in ("-c", value)]
        r = self._run(repo, *options, "config", "--get", key, ok=(0, 1))
        return None if r.returncode else r.text().removesuffix("\n")

    def settings(self, repo, pattern, *, local=True, overrides=()):
        options = [arg for value in overrides for arg in ("-c", value)]
        scope = ["--local"] if local else []
        r = self._run(repo, *options, "config", *scope, "-z", "--get-regexp", pattern, ok=(0, 1))
        return [(row.partition("\n")[0], row.partition("\n")[2]) for row in _fields(r.stdout)]

    def set_config(self, repo, key, value):
        if value is None:
            self._run(repo, "config", "--local", "--unset-all", key, ok=(0, 5))
        else:
            self._run(repo, "config", "--local", key, value)

    def has_remote(self, repo, name):
        return self._run(repo, "remote", "get-url", name, ok=(0, 2, 128)).returncode == 0

    def remotes(self, repo):
        return {name: self._line(repo, "remote", "get-url", name)
                for name in self._line(repo, "remote").splitlines()}

    def remote_refs(self, repo, remote, patterns=()):
        rows = self._line(repo, "ls-remote", remote, *patterns)
        return {name: oid for oid, name in (row.split() for row in rows.splitlines())}

    def fetch_branch(self, repo, name):
        self._run(repo, "fetch", "origin", f"+refs/heads/{name}:refs/remotes/origin/{name}")

    def push_ref(self, repo, remote, ref, source, *, force=False, validation=False, receive_pack=None):
        flags = (["--force"] if force else []) + (["--no-verify"] if validation else [])
        if receive_pack:
            flags.append(f"--receive-pack={receive_pack}")
        self._run(repo, "push", "-q", *flags, remote, f"{source or ''}:{ref}")

    def clone_for_checks(self, repo, path):
        self._run(repo, "clone", "-q", "--shared", "--no-checkout", self.root(repo), path)
