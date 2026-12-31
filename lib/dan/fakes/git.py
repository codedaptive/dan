"""A repository per root, shared by linked checkouts. Tests edit checkout.files as a working directory."""
import fnmatch
import re
from difflib import SequenceMatcher
from pathlib import PurePosixPath
from threading import Lock

from dan.fakes.clock import FakeClock
from dan.ports.git import LeaseRejected
from dan.model.errors import GitError
from dan.model.git import Change, Commit, Worktree

from .git_detach import detach
from .git_objects import Checkout, Repository, oid, selected
from .git_patch import file_patch
from .git_requests import commit_requests


_create_lock = Lock()


def _delta(before, after):
    return sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))


def _merge_lines(base, current, incoming):
    """Combine disjoint changes using offsets into the common ancestor."""
    if any(data is None or b"\0" in data for data in (base, current, incoming)):
        return None
    original = base.splitlines(True)
    edits = []
    for data in (current, incoming):
        lines = data.splitlines(True)
        for op, start, stop, a, b in SequenceMatcher(None, original, lines, autojunk=False).get_opcodes():
            if op != "equal":
                edits.append((start, stop, lines[a:b]))
    merged = []
    cursor = 0
    for start, stop, lines in sorted(edits):
        if start < cursor or start == cursor and merged:
            return None
        merged.extend(original[cursor:start])
        merged.extend(lines)
        cursor = stop
    return b"".join(merged + original[cursor:])


def _apply(base, current, incoming):
    result, conflicts = current.copy(), []
    for path in _delta(base, incoming):
        if current.get(path) not in (base.get(path), incoming.get(path)):
            merged = _merge_lines(base.get(path), current.get(path), incoming.get(path))
            if merged is None:
                conflicts.append(path)
            else:
                result[path] = merged
        elif path in incoming:
            result[path] = incoming[path]
        else:
            result.pop(path, None)
    return result, conflicts


class FakeGit:
    def __init__(self, clock: FakeClock, *, files=None):
        self.filesystem = files
        self.config_files: dict[str, list[tuple[str, str]]] = {}
        self.missing_folders: set[str] = set()
        self.repositories: dict[str, Repository] = {}
        self.clock = clock
        self.remote_seconds = 0.0

    def init(self, repo):
        store = Repository(repo)
        self.repositories[repo] = store
        return store

    def _repo(self, repo):
        try:
            return self.repositories[self.root(repo)]
        except KeyError as e:
            raise GitError(f"no repository at {repo}") from e

    def working(self, repo):
        return self._repo(repo).checkouts[self.root(repo)]

    def inside_worktree(self, repo):
        try:
            root = self.root(repo)
        except GitError:
            return False
        return not PurePosixPath(repo).is_relative_to(root + "/.git")

    def root(self, repo):
        for path in (PurePosixPath(repo), *PurePosixPath(repo).parents):
            if str(path) in self.repositories:
                return str(path)
        raise GitError(f"no repository at {repo}")

    def checkout_name(self, repo):
        from dan.paths.git import checkout_name
        return checkout_name(self.remotes(repo).get("origin"), PurePosixPath(self.git_dir(repo, common=True)))

    def git_dir(self, repo, *, common=False):
        store = self._repo(repo)
        folder = store.root + "/.git"
        if not common and self.root(repo) != store.root:
            folder += "/worktrees/" + PurePosixPath(self.root(repo)).name
        return folder

    def git_path(self, repo, name):
        return self.git_dir(repo, common=name == "info/exclude") + "/" + name

    def resolve(self, repo, revision="HEAD", *, short=None):
        store = self._repo(repo)
        key = store.resolve(self.working(repo), revision)
        if short is None:
            return key
        size = max(4, short or 7)
        while any(other != key and other.startswith(key[:size])
                  for objects in (store.commits, store.blobs, store.trees) for other in objects):
            size += 1
        return key[:size]

    def symbolic_ref(self, repo, ref="HEAD"):
        return self.working(repo).branch if ref == "HEAD" else None

    def object_type(self, repo, revision):
        key = self.resolve(repo, revision)
        store = self._repo(repo)
        return "commit" if key in store.commits else "tree" if key in store.trees else "blob"

    def blob(self, repo, revision):
        key = self.resolve(repo, revision)
        try:
            return self._repo(repo).blobs[key]
        except KeyError as e:
            raise GitError(f"not a blob {revision}") from e

    def tree(self, repo, revision, *, recursive=True, paths=(), directories=False):
        store = self._repo(repo)
        key = self.resolve(repo, revision)
        if key in store.commits:
            key = store.commits[key].tree
        return {p: e for p, e in store.walk(key, recursive, directories) if selected(p, paths)}

    def _contents(self, repo, revision):
        store = self._repo(repo)
        return {p: store.blobs[e.oid] for p, e in self.tree(repo, revision).items()}

    def refs(self, repo, prefixes=(), *, merged=None):
        refs = self._repo(repo).refs
        return {ref: refs[ref] for ref in sorted(refs)
                if (not prefixes or selected(ref, prefixes)) and (not merged or self.is_ancestor(repo, ref, merged))}

    def stashes(self, repo):
        return list(self._repo(repo).stashes)

    def valid_branch(self, repo, name):
        return (name != "HEAD" and not name.startswith("-") and not name.endswith(".")
                and not re.search(r"[\x00-\x20\x7f~^:?*\[\\]|\.\.|@\{", name)
                and all(part and not part.startswith(".") and not part.endswith(".lock") for part in name.split("/")))

    def create_branch(self, repo, name, start):
        if not self.valid_branch(repo, name):
            raise GitError("invalid branch")
        self.update_ref(repo, "refs/heads/" + name, start, expected="")

    def delete_branch(self, repo, name):
        ref = "refs/heads/" + name
        store = self._repo(repo)
        if ref not in store.refs or any(w.branch == ref for w in store.checkouts.values()):
            raise GitError(f"cannot delete branch {name}")
        del store.refs[ref]

    def update_ref(self, repo, ref, target, *, expected=None, reason=""):
        refs = self._repo(repo).refs
        if expected is not None and refs.get(ref, "") != expected:
            raise GitError(f"ref moved {ref}")
        if target is None:
            refs.pop(ref, None)
        else:
            refs[ref] = self.resolve(repo, target)

    def drop_origin_refs(self, repo):
        for ref in self.refs(repo, ("refs/remotes/origin/",)):
            del self._repo(repo).refs[ref]

    def _ancestors(self, repo, tip):
        return self._repo(repo).reachable([self.resolve(repo, tip)])

    def is_ancestor(self, repo, older, newer):
        return self.resolve(repo, older) in self._ancestors(repo, newer)

    def merge_bases(self, repo, left, right, *, first=False):
        both = self._ancestors(repo, left) & self._ancestors(repo, right)
        bases = self.independent(repo, sorted(both))
        return bases[:1] if first else bases

    def independent(self, repo, revisions):
        tips = dict.fromkeys(self.resolve(repo, r) for r in revisions)
        redundant = set()
        for tip in tips:
            redundant.update(self._ancestors(repo, tip) - {tip})
        return [tip for tip in tips if tip not in redundant]

    def log(self, repo, tips=("HEAD",), *, exclude=(), first_parent=False, merges=None, reverse=False,
            limit=None, since=None, grep=None, ignore_missing=False):
        store = self._repo(repo)
        starts = []
        for tip in tips:
            try:
                starts.append(self.resolve(repo, tip))
            except GitError:
                if not ignore_missing:
                    raise
        keys = store.reachable(starts, first_parent) - store.reachable(self.resolve(repo, e) for e in exclude)
        rows = [c for c in reversed(store.commits.values()) if c.oid in keys
                and (merges is None or merges == (len(c.parents) > 1))
                and (since is None or c.timestamp >= since) and (grep is None or re.search(grep, c.message, re.MULTILINE))]
        rows.sort(key=lambda c: c.timestamp, reverse=True)
        rows = rows[:limit]
        return rows[::-1] if reverse else rows

    def count_since(self, repo, base):
        return len(self._ancestors(repo, "HEAD") - self._ancestors(repo, base))

    def tip_time(self, repo):
        return float(self._repo(repo).commits[self.resolve(repo)].timestamp)

    def touched_paths(self, repo, *, exclude):
        names = set()
        for commit in self.log(repo, exclude=exclude, merges=False):
            if commit.parents:
                names.update(self.changed_paths(repo, commit.parents[0], commit.oid))
            else:
                names.update(self.tree(repo, commit.oid))
        return sorted(names)

    def divergence(self, repo, left, right):
        a, b = self._ancestors(repo, left), self._ancestors(repo, right)
        return len(a - b), len(b - a)

    def unmatched_commits(self, repo, upstream, tip):
        def delta(c):
            old = self._contents(repo, c.parents[0]) if c.parents else {}
            new = self._contents(repo, c.oid)
            return tuple((p, old.get(p), new.get(p)) for p in _delta(old, new))
        other = {delta(c) for c in self.log(repo, (upstream,), exclude=(tip,), merges=False)}
        return [c.oid for c in self.log(repo, (tip,), exclude=(upstream,), merges=False, reverse=True)
                if delta(c) not in other]

    def show_commit(self, repo, revision):
        c = self.log(repo, (revision,), limit=1)[0]
        base = c.parents[0] if c.parents else self._repo(repo).store_tree({})
        return f"commit {c.oid}\nAuthor: {c.author}\n\n{c.message}\n" + self.patch(repo, base, c.oid).decode(errors="replace")

    def merge_edits(self, repo, revision):
        parents = self.log(repo, (revision,), limit=1)[0].parents
        return sorted(set.intersection(*(set(self.changed_paths(repo, p, revision)) for p in parents))) if parents else []

    def _tracked(self, repo):
        work = self.working(repo)
        return {p: work.files[p] for p in work.index if p in work.files}

    def changed_paths(self, repo, base="HEAD", head=None, *, paths=(), staged=False):
        right = self._contents(repo, head) if head else self.working(repo).index if staged else self._tracked(repo)
        return [p for p in _delta(self._contents(repo, base), right) if selected(p, paths)]

    def changes(self, repo, base, head, *, detect_moves=False):
        old, new = self.tree(repo, base), self.tree(repo, head)
        moves = {}
        if detect_moves:
            deleted = sorted(old.keys() - new.keys())
            for path in sorted(new.keys() - old.keys()):
                source = next((p for p in deleted if old[p] == new[path]), None)
                if source:
                    moves[path] = source
                    deleted.remove(source)
        rows = []
        for path in _delta(old, new):
            if path in moves.values():
                continue
            status = "R100" if path in moves else "A" if path not in old else "D" if path not in new else "M"
            rows.append(Change(path, status, old.get(moves.get(path, path)), new.get(path), moves.get(path)))
        return rows

    def patch(self, repo, base, head=None, *, paths=(), context=3, binary=False):
        old = self._contents(repo, base)
        new = self._contents(repo, head) if head else self._tracked(repo)
        return b"".join(file_patch(p, old.get(p), new.get(p), context, binary)
                        for p in _delta(old, new) if selected(p, paths))

    def untracked_patch(self, repo, path):
        if path not in self.working(repo).files:
            raise GitError(f"missing file {path}")
        return file_patch(path, None, self.working(repo).files[path], 3, True)

    def patch_present(self, repo, revision, patch):
        tree = self.tree(repo, revision)
        sections = patch.split(b"diff --git ")[1:]
        if not sections:
            raise GitError("invalid patch")
        for section in sections:
            _, sep, raw_path = section.split(b"\n", 1)[0].partition(b" b/")
            if not sep:
                raise GitError("missing patch path")
            path = raw_path.decode(errors="surrogateescape")
            match = re.search(rb"^index [a-f0-9]+\.\.([a-f0-9]+)", section, re.MULTILINE)
            if not match:
                raise GitError("missing patch index")
            after = tree[path].oid if path in tree else "0" * 40
            if after.startswith(match[1].decode()):
                continue
            # A later commit may have changed another part of this file. Check the
            # post-image of each text hunk, including context, against the target.
            hunks = re.split(rb"^@@ [^\n]+\n", section, flags=re.MULTILINE)[1:]
            if not hunks or path not in tree or b"new file mode " in section:
                return False
            data = self.blob(repo, after)
            for hunk in hunks:
                content = b"".join(line[1:] for line in hunk.splitlines(True) if line[:1] in (b"+", b" "))
                if not content or content not in data:
                    return False
        return True

    def matching_files(self, repo, pattern, *, revision=None, paths=()):
        files = self._contents(repo, revision) if revision else self._tracked(repo)
        try:
            return sorted(p for p, data in files.items() if selected(p, paths) and re.search(pattern.encode(), data, re.MULTILINE))
        except re.error as e:
            raise GitError(str(e)) from e

    def tracks_top(self, repo, top):
        return any(top == "." or p.split("/")[0].casefold() == top.casefold() for p in self.files(repo))

    def _untracked(self, repo, paths, *, include_ignored=False):
        w = self.working(repo)
        return [p for p in w.files if p not in w.index and selected(p, paths)
                and (include_ignored or not self.ignored(repo, p))]

    def files(self, repo, *, untracked=False, paths=()):
        if untracked:
            return sorted(self._untracked(repo, paths))
        return sorted(p for p in self.working(repo).index if selected(p, paths))

    def status(self, repo, *, untracked="all"):
        w = self.working(repo)
        head = self._contents(repo, "HEAD") if w.detached or w.branch in self._repo(repo).refs else {}
        def letter(path, old, new):
            if old.get(path) == new.get(path):
                return " "
            return "A" if path not in old else "D" if path not in new else "M"
        result = {}
        for path in sorted(head.keys() | w.index.keys()):
            code = letter(path, head, w.index) + (letter(path, w.index, w.files) if path in w.index else " ")
            if code != "  ":
                result[path] = code
        if untracked != "no":
            for path in self.files(repo, untracked=True):
                if untracked == "normal":
                    for parent in reversed(PurePosixPath(path).parents[:-1]):
                        if not any(p.startswith(str(parent) + "/") for p in w.index):
                            path = str(parent) + "/"
                            break
                result[path] = "??"
        result.update(dict.fromkeys(w.conflicts, "UU"))
        return result

    def ignored(self, repo, path):
        w = self.working(repo)
        rules = w.files.get(".gitignore", b"").decode().splitlines()
        exclude = self.git_path(repo, "info/exclude")
        if self.filesystem is not None and self.filesystem.exists(exclude):
            rules.extend(self.filesystem.read_text(exclude).splitlines())
        return path not in w.index and any(selected(path, (s.removeprefix("/"),))
                                           for s in rules if s and not s.startswith("#"))

    def attribute(self, repo, path, name):
        value = "unspecified"
        for line in self.working(repo).files.get(".gitattributes", b"").decode().splitlines():
            words = line.split()
            if words and selected(path, (words[0],)):
                for item in words[1:]:
                    key, _, setting = item.partition("=")
                    if key.lstrip("-") == name:
                        value = setting or ("unset" if key.startswith("-") else "set")
        return value

    def sparse_paths(self, repo):
        return self.working(repo).sparse

    def worktrees(self, repo):
        store = self._repo(repo)
        return [Worktree(w.path, store.refs.get(w.branch, w.detached), w.branch, w.locked, w.missing)
                for w in store.checkouts.values()]

    def add_worktree(self, repo, path, start, *, branch=None, detached=False, force=False):
        store = self._repo(repo)
        key = self.resolve(repo, start)
        if path in self.repositories or (branch and detached):
            raise GitError("invalid worktree")
        ref = "refs/heads/" + (branch or start.removeprefix("refs/heads/"))
        if branch:
            self.create_branch(repo, branch, key)
        if detached or ref not in store.refs:
            ref = None
        elif not force and any(w.branch == ref for w in store.checkouts.values()):
            raise GitError("branch already checked out")
        files = self._contents(repo, key)
        store.checkouts[path] = Checkout(path, ref, "" if ref else key, files.copy(), files)
        self.repositories[path] = store

    def remove_worktree(self, repo, path, *, force=0):
        store = self._repo(repo)
        if path not in store.checkouts or path == store.root:
            raise GitError("not a linked checkout")
        if (not force and self.status(path)) or (store.checkouts[path].locked and force < 2):
            raise GitError("worktree dirty or locked")
        del self.repositories[path], store.checkouts[path]

    def prune_worktrees(self, repo):
        for w in self.worktrees(repo):
            if w.prunable and not w.locked:
                self.remove_worktree(repo, w.path, force=1)

    def checkout(self, repo, revision, *, detached=False, force=False):
        w = self.working(repo)
        key = self.resolve(repo, revision)
        ref = "refs/heads/" + revision
        if not detached and ref in self._repo(repo).refs:
            if any(t.branch == ref and t.path != w.path for t in self.worktrees(repo)):
                raise GitError("branch already checked out")
        else:
            ref = None
        if detached and not force:
            detach(self, repo, key)
            return
        if not force and self.status(repo, untracked="no"):
            raise GitError("local changes")
        w.branch, w.detached = ref, "" if ref else key
        self.reset(repo, key)

    def stage(self, repo, paths=(), *, tracked_only=False):
        w = self.working(repo)
        for path in w.files.keys() | w.index.keys():
            if not selected(path, paths) or (path not in w.index and (tracked_only or self.ignored(repo, path))):
                continue
            if path in w.files:
                w.index[path] = w.files[path]
            else:
                w.index.pop(path, None)
            if path in w.conflicts:
                w.conflicts.remove(path)

    def restore(self, repo, paths, *, source="HEAD", index_only=False):
        w = self.working(repo)
        tree = self._contents(repo, source)
        matched = [p for p in w.index.keys() | tree.keys() if selected(p, paths)]
        if not paths or not matched:
            raise GitError("missing path")
        for path in matched:
            for target in [w.index] if index_only else [w.index, w.files]:
                if path in tree:
                    target[path] = tree[path]
                else:
                    target.pop(path, None)

    def remove_files(self, repo, paths, *, index_only=False):
        w = self.working(repo)
        if not paths:
            raise GitError("missing path")
        for path in list(w.index):
            if selected(path, paths):
                del w.index[path]
                if not index_only:
                    w.files.pop(path, None)

    def clean(self, repo, paths, *, include_ignored=False):
        if paths:
            w = self.working(repo)
            for path in self._untracked(repo, paths, include_ignored=include_ignored):
                del w.files[path]

    def snapshot_tree(self, repo, *, tracked_only=False, keep_head=()):
        w = self.working(repo)
        files = self._tracked(repo)
        if not tracked_only:
            files.update({p: w.files[p] for p in self.files(repo, untracked=True)})
        if keep_head:
            head = self._contents(repo, "HEAD") if w.detached or w.branch in self._repo(repo).refs else {}
            for p in files.keys() | head.keys():
                if selected(p, keep_head):
                    if p in head:
                        files[p] = head[p]
                    else:
                        files.pop(p, None)
        return self._repo(repo).store_tree(files)

    def write_tree(self, repo):
        if self.conflicts(repo):
            raise GitError("unmerged files")
        return self._repo(repo).store_tree(self.working(repo).index)

    def read_tree(self, repo, revision):
        self.working(repo).index = self._contents(repo, revision)

    def refresh_index(self, repo):
        if self.conflicts(repo):
            raise GitError("unmerged files")

    def commit_tree(self, repo, tree, parents, message):
        store = self._repo(repo)
        if tree not in store.trees:
            raise GitError("invalid tree")
        parents = tuple(self.resolve(repo, p + "^{commit}") for p in parents)
        now = int(self.clock.now())
        author = store.settings.get("user.name", "Dan")
        body = message.rstrip("\n") + "\n"
        key = oid("commit", repr((tree, parents, author, now, body)).encode())
        email = store.settings.get("user.email", "dan@example.invalid")
        trailers = []
        if "\n\n" in body:
            last = body.rsplit("\n\n", 1)[1]
            for line in last.splitlines():
                if trailers and line.startswith((" ", "\t")):
                    trailers[-1] += " " + line.strip()
                elif re.match(r"^[\w-]+:", line):
                    trailers.append(line)
                else:
                    trailers.clear()
                    break
        store.commits[key] = Commit(key, tree, parents, now, author, body, email, tuple(trailers))
        return key

    def _move_head(self, repo, key):
        w = self.working(repo)
        if w.branch:
            self._repo(repo).refs[w.branch] = key
        else:
            w.detached = key
        w.operation = w.merging = None
        w.conflicts.clear()

    def commit(self, repo, message, *, amend=False, allow_empty=False):
        w, store = self.working(repo), self._repo(repo)
        old = store.refs.get(w.branch, w.detached)
        tree = self.write_tree(repo)
        if amend and not old:
            raise GitError("no commit to amend")
        if not allow_empty and not amend and not w.merging and (store.commits[old].tree == tree if old else not w.index):
            raise GitError("nothing to commit")
        parents = store.commits[old].parents if amend else tuple(p for p in (old, w.merging) if p)
        key = self.commit_tree(repo, tree, parents, message)
        self._move_head(repo, key)
        return key

    def merge_preview(self, repo, left, right):
        bases = self.merge_bases(repo, left, right)
        if not bases:
            raise GitError("unrelated histories")
        result, conflicts = _apply(self._contents(repo, bases[0]), self._contents(repo, left), self._contents(repo, right))
        return (None, conflicts) if conflicts else (self._repo(repo).store_tree(result), [])

    def _integrate(self, repo, base, source, operation):
        w = self.working(repo)
        merged, w.conflicts = _apply(base, w.index, source)
        if w.conflicts:
            w.operation = operation
            raise GitError("conflict", 1)
        self._replace(repo, merged)

    def _replace(self, repo, files):
        w = self.working(repo)
        for p in w.index.keys() - files.keys():
            w.files.pop(p, None)
        w.files.update(files)
        w.index = files.copy()

    def merge(self, repo, revision, *, ff_only=False, squash=False):
        key = self.resolve(repo, revision)
        if self.is_ancestor(repo, key, "HEAD"):
            return
        if self.is_ancestor(repo, "HEAD", key) and not squash:
            self.reset(repo, key)
            return
        if ff_only:
            raise GitError("not a fast-forward")
        bases = self.merge_bases(repo, "HEAD", key)
        if not bases:
            raise GitError("unrelated histories")
        if not squash:
            self.working(repo).merging = key
        self._integrate(repo, self._contents(repo, bases[0]), self._contents(repo, key), "merge")
        if not squash:
            self.commit(repo, f"Merge {revision}")

    def conflicts(self, repo):
        return list(self.working(repo).conflicts)

    def abort(self, repo, operation):
        if self.working(repo).operation != operation:
            raise GitError("no operation to abort")
        self.reset(repo)

    def reset(self, repo, revision="HEAD", *, keep_local=False):
        key = self.resolve(repo, revision + "^{commit}")
        files = self._contents(repo, key)
        w = self.working(repo)
        if keep_local:
            files_to_keep = {p: w.files[p] for p in _delta(w.index, w.files) if p in w.files}
            if set(files_to_keep).intersection(_delta(w.index, files)):
                raise GitError("local changes")
        self._replace(repo, files)
        if keep_local:
            w.files.update(files_to_keep)
        self._move_head(repo, key)

    def pick(self, repo, revision):
        c = self.log(repo, (revision,), limit=1)[0]
        if len(c.parents) > 1:
            raise GitError("merge needs a mainline")
        base = self._contents(repo, c.parents[0]) if c.parents else {}
        self._integrate(repo, base, self._contents(repo, c.oid), "cherry-pick")

    def revert(self, repo, revision, *, mainline=None):
        c = self.log(repo, (revision,), limit=1)[0]
        if (len(c.parents) > 1 and not mainline) or (mainline is not None and not 1 <= mainline <= len(c.parents)):
            raise GitError("invalid mainline")
        prior = self._contents(repo, c.parents[(mainline or 1) - 1]) if c.parents else {}
        self._integrate(repo, self._contents(repo, c.oid), prior, "revert")
        self.commit(repo, f'Revert "{c.message.splitlines()[0]}"\n\nThis reverts commit {c.oid}.')

    def query_config(self, repo, options, query, env):
        from dan.model.process import Result
        if repo in self.missing_folders:
            return Result(128, stderr=f"fatal: cannot change to '{repo}': No such file or directory\n".encode())
        try:
            rows = list(self._repo(repo).settings.items())
        except GitError:
            rows = []
        import shlex
        sources = self.config_files
        for index in range(int(env.get("GIT_CONFIG_COUNT", "0"))):
            rows.append((env[f"GIT_CONFIG_KEY_{index}"].lower(), env[f"GIT_CONFIG_VALUE_{index}"]))
        for option in shlex.split(env.get("GIT_CONFIG_PARAMETERS", "")):
            key, _, value = option.partition("=")
            rows.append((key.lower(), value))
        for source in (str(PurePosixPath(env.get("HOME", "/")) / ".gitconfig"), env.get("GIT_CONFIG_GLOBAL"),
                       env.get("GIT_CONFIG"), str(PurePosixPath(env.get("GIT_COMMON_DIR", "")) / "config"),
                       str(PurePosixPath(env.get("GIT_DIR", "")) / "config")):
            rows.extend(sources.get(source, ()))
        options = iter(options)
        for flag in options:
            if flag.startswith("--git-dir=") or flag == "--git-dir":
                folder = flag.partition("=")[2] or next(options, "")
                rows.extend(sources.get(str(PurePosixPath(folder) / "config"), ()))
                continue
            if flag == "-c" or flag == "--config-env":
                setting = next(options, "")
            elif flag.startswith("--config-env="):
                setting = flag.partition("=")[2]
            elif flag.startswith("-c"):
                setting = flag[2:]
            else:
                continue
            key, _, value = setting.partition("=")
            if flag.startswith("--config-env"):
                value = env.get(value, "")
            if key.lower() == "include.path":
                rows.extend(sources.get(value, ()))
            else:
                rows.append((key.lower(), value))
        if "--get" in query:
            values = [v for k, v in rows if k == query[-1].lower()]
            return Result(0, (values[-1] + "\n").encode()) if values else Result(1)
        data = "".join(f"{k}\n{v}\0" for k, v in rows if re.search(query[-1], k))
        return Result(0 if data else 1, data.encode())

    def config(self, repo, key, *, overrides=()):
        rows = self.settings(repo, "^" + re.escape(key.lower()) + "$", local=False, overrides=overrides)
        return rows[-1][1] if rows else None

    def settings(self, repo, pattern, *, local=True, overrides=()):
        rows = list(self._repo(repo).settings.items())
        if not local:
            rows.extend((s.partition("=")[0].lower(), s.partition("=")[2]) for s in overrides)
        try:
            return [(k, v) for k, v in rows if re.search(pattern, k)]
        except re.error as e:
            raise GitError(str(e)) from e

    def set_config(self, repo, key, value):
        settings = self._repo(repo).settings
        if value is None:
            settings.pop(key.lower(), None)
        else:
            settings[key.lower()] = value

    def remotes(self, repo):
        return {key[7:-4]: url for key, url in self.settings(repo, r"^remote\..+\.url$")}

    def _remote(self, repo, remote):
        path = self.remotes(repo).get(remote, remote)
        if path not in self.repositories:
            raise GitError(f"unknown remote {remote}")
        return self._repo(path)

    def _wait_for_remote(self, remote, timeout):
        if timeout is not None and self.remote_seconds > timeout:
            self.clock.sleep(timeout)
            raise GitError(f"remote {remote} passed its {timeout}s deadline", timeout=timeout)
        self.clock.sleep(self.remote_seconds)

    def remote_refs(self, repo, remote, patterns=(), *, timeout=None):
        store = self._remote(repo, remote)
        self._wait_for_remote(remote, timeout)
        refs = store.refs.copy()
        if store.checkouts[store.root].branch in refs:
            refs["HEAD"] = self.resolve(store.root)
        return {k: v for k, v in refs.items() if not patterns or any(
            fnmatch.fnmatchcase(k, s) or fnmatch.fnmatchcase(k, "*/" + s) for s in patterns)}

    def fetch_branch(self, repo, name, *, timeout=None):
        source, dest = self._remote(repo, "origin"), self._repo(repo)
        self._wait_for_remote("origin", timeout)
        key = self.resolve(source.root, "refs/heads/" + name)
        dest.copy_history(source, key)
        dest.refs["refs/remotes/origin/" + name] = key

    def create_ref_absent(self, repo, remote, ref, source, *, timeout=None):
        if not source or not ref.startswith("refs/"):
            raise GitError("expected a source and full destination ref")
        dest = self._remote(repo, remote)
        self._wait_for_remote(remote, timeout)
        key = self.resolve(repo, source)
        dest.copy_history(self._repo(repo), key)
        with _create_lock:
            if ref in dest.refs:
                return "rejected"
            dest.refs[ref] = key
            return "created"

    def delete_ref_leased(self, repo, remote, ref, expected_tip, *, timeout=None):
        if not expected_tip or self.remote_refs(repo, remote, (ref,), timeout=timeout).get(ref) != expected_tip:
            raise LeaseRejected("missing or moved remote ref")
        del self._remote(repo, remote).refs[ref]

    def push_ref(self, repo, remote, ref, source, *, force=False, validation=False, receive_pack=None,
                 timeout=None):
        dest = self._remote(repo, remote)
        self._wait_for_remote(remote, timeout)
        if source is None:
            if ref not in dest.refs:
                raise GitError("no remote ref")
            del dest.refs[ref]
        else:
            key = self.resolve(repo, source)
            if not force and ref in dest.refs and not self.is_ancestor(repo, dest.refs[ref], key):
                raise GitError("not a fast-forward")
            dest.copy_history(self._repo(repo), key)
            dest.refs[ref] = key

    def clone_for_checks(self, repo, path):
        if path in self.repositories:
            raise GitError("destination exists")
        source = self._repo(repo)
        clone = self.init(path)
        clone.settings["remote.origin.url"] = source.root
        for name in source.refs:
            if name.startswith("refs/heads/"):
                self.fetch_branch(path, name[11:])
        branch = self.working(source.root).branch
        if branch:
            clone.checkouts[path].branch = branch
            clone.refs[branch] = self.resolve(repo, branch)
            clone.refs["refs/remotes/origin/HEAD"] = clone.refs[branch]

    def verified_commit(self, repo, revision):
        try:
            return self.resolve(repo, f"{revision}^{{commit}}")
        except GitError:
            return ""

    def revision(self, repo, name, *, verify=False, quiet=False):
        return self.resolve(repo, name)

    def current_branch(self, repo):
        return (self.symbolic_ref(repo) or "").removeprefix("refs/heads/")

    def tree_names(self, repo, revision, *, directories=()):
        if directories:
            return [p for p in self.tree(repo, revision, directories=True) if p in directories]
        return list(self.tree(repo, revision))

    def squash_refs(self, repo):
        return [(ref, oid, self.trailer(repo, oid, "Wuji-Change-Id"))
                for ref, oid in self.refs(repo, ("refs/wuji/squash/", "refs/wuji/request-squash/")).items()]

    def ref_message(self, repo, ref):
        return "".join(self.log(repo, (oid,), limit=1)[0].message.rstrip("\n") + "\n\n"
                       for oid in self.refs(repo, (ref,)).values())

    def ref_change(self, repo, ref):
        return "\n".join(self.trailer(repo, oid, "Wuji-Change-Id") for oid in self.refs(repo, (ref,)).values())

    def trailer(self, repo, revision, key):
        commit = self.log(repo, (revision,), limit=1)[0]
        return "".join(line.partition(":")[2].strip() for line in commit.trailers
                       if line.partition(":")[0].lower() == key.lower())

    def commit_requests(self, repo, revisions):
        return commit_requests(self, repo, revisions)

    def ahead(self, repo, base, tip):
        return not self.is_ancestor(repo, tip, base)

    def parent_and_base(self, repo, commit, origin):
        return self.resolve(repo, commit + "^"), self.resolve(repo, origin + "^{commit}")

    def diff_text(self, repo, base, tip):
        return self.patch(repo, base, tip).decode()
