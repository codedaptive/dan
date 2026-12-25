from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Never

from dan.model.errors import GitError, WujiRefused
from dan.model.history import Refusal

if TYPE_CHECKING:
    from dan.fakes.wuji import FakeWuji


def _refuse(fields: dict, reason: Refusal, code: int | None) -> Never:
    raise WujiRefused(dict(fields, ok=False, exit=code, outcome=reason.value,
                           lines=[reason.value], reason=reason.value))


def _ancestor(parents, old, tip):
    pending, seen = [tip], set()
    while pending:
        current = pending.pop()
        if current == old:
            return True
        if current not in seen:
            seen.add(current)
            pending.extend(parents.get(current, ()))
    return False


class Checkpoint:
    def __init__(self, wuji: FakeWuji):
        self.wuji = wuji
        self.refs: dict[str, str] = {}
        self.refuse_push = self.mismatch = self.unreachable = self.hang = False

    def remote_tip(self, ref: str) -> str | None:
        w = self.wuji
        if w.git:
            return w.git.remote_refs(w.config[0], w.checkpoint_remote, (ref,)).get(ref)
        return self.refs.get(ref)

    def diverge(self, ref: str) -> str:
        w = self.wuji
        tip = self.remote_tip(ref)
        if w.git:
            remote = w.git.remotes(w.config[0])[w.checkpoint_remote]
            tree = w.git.resolve(remote, f"{tip}^{{tree}}")
            foreign = w.git.commit_tree(remote, tree, (tip,), "moved")
            w.git.update_ref(remote, ref, foreign)
        else:
            foreign = self.refs[ref] = w._commit(w.trees[tip], (tip,), "moved")
        return foreign

    def _read(self, fields):
        try:
            fields["remote_commit"] = self.remote_tip(fields["ref"])
        except GitError:
            _refuse(fields, Refusal.REMOTE_UNREACHABLE, 5)
        return fields["remote_commit"]

    def _push(self, fields, checked):
        w = self.wuji
        tip = fields["commit"]
        if self.unreachable:
            _refuse(fields, Refusal.REMOTE_UNREACHABLE, 5)
        old = self._read(fields)
        if old == tip:
            return "already-pushed"
        rewrite = old is not None and not _ancestor(w.parents, old, tip)
        if rewrite and old != checked:
            _refuse(fields, Refusal.REMOTE_DIVERGED, 3)
        if self.refuse_push:
            _refuse(fields, Refusal.PUSH_REFUSED, 3)
        self._write(fields, rewrite)
        if self._read(fields) != tip:
            _refuse(fields, Refusal.CHECK_MISMATCH, 5)
        return "pushed"

    def _write(self, fields, rewrite):
        w = self.wuji
        ref, tip = fields["ref"], fields["commit"]
        if w.git:
            try:
                w.git.push_ref(w.config[0], fields["remote"], ref, tip, force=rewrite)
            except GitError:
                _refuse(fields, Refusal.PUSH_FAILED, 5)
        else:
            self.refs[ref] = tip
        if self.mismatch:
            self.mismatch = False
            self.diverge(ref)

    def save_push(self, folder: Path, paths: tuple[str, ...], sentence: str | None) -> dict:
        fields = dict(verb="save-push", kept=None, saved=[], commit=None, remote=None,
                      ref=None, remote_commit=None, unsaved=[], reason=None)
        if self.hang:
            self.hang = False
            _refuse(fields, Refusal.TIMEOUT, None)
        w = self.wuji
        f = w._folder(folder)
        branch = f"req/{f.zone}/{f.request}" if f.request else f"zone/{f.zone}"
        ref, remote = f"refs/heads/{branch}", w.checkpoint_remote
        if not remote or (w.git and not w.git.has_remote(w.config[0], remote)):
            raise WujiRefused(dict(fields, ref=ref, ok=False, exit=2, outcome=Refusal.NO_REMOTE.value,
                                   lines=[Refusal.NO_REMOTE.value]))
        if sentence is not None:
            try:
                fields["saved"] = w.save(folder, paths, sentence)["saved"]
            except WujiRefused as error:
                raise WujiRefused(dict(fields, **error.answer) | {"verb": "save-push"}) from error
        fields.update(commit=f.tip, remote=remote, ref=ref, unsaved=sorted(f.edits))
        outcome = self._push(fields, f.checked)
        f.checked = f.tip
        return dict(fields, ok=True, exit=0, outcome=outcome, lines=[])
