"""Dan's ccwuji JSON boundary. Every child goes through the injected process port."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from dan.failures.append_fault import append_fault
from dan.model.dan_version import dan_version
from dan.model.errors import FileError, JjError, ProcessError, TextError, WujiRefused
from dan.model.lock_wait_bound import LOCK_WAIT_BOUND
from dan.model.wuji import PUBLISH_EVIDENCE, lock_held, supported_version
from dan.model.wuji_held_flags import held_flags
from dan.paths.old_stored_names import OLD_STORED

if TYPE_CHECKING:
    from dan.model.files import FilePath
    from dan.ports.clock import Clock
    from dan.ports.files import Files
    from dan.ports.proc import Proc


def _each(option, values):
    return [arg for value in values for arg in (option, value)]


class Wuji:
    def __init__(
        self, proc: Proc, files: Files, clock: Clock, *, binary: str, env: dict[str, str],
        history=False, fault_log: FilePath | None = None, bound: float = LOCK_WAIT_BOUND
    ):
        self.proc, self.files, self.clock = proc, files, clock
        self.binary = binary
        self.history = history
        self.fault_log = fault_log
        self.bound = bound
        self.env = env if history else dict(env)

    def command(self, args, cwd, *, actor=OLD_STORED.made_by, key=None, wait=True,
                timeout: float | None = None, deadline: float | None = None) -> dict:
        expires = self.clock.monotonic() + deadline if deadline is not None else None
        argv = self._argv(args, actor, key)
        env = self.env if wait else {**self.env, "WUJI_FOLDERS_WAIT_SECS": "0"}
        self._clear_stale_lock(cwd)
        started = None
        faulted = False
        held = None
        while True:
            timeout = self._time_left(args[0], timeout, expires, deadline, held)
            answer = self._invoke(args[0], argv, cwd, env, timeout)
            if answer.get("ok") is True:
                return answer
            if not self.history:
                answer.setdefault("verb", args[0])
                answer.setdefault("outcome", "failed")
            held = lock_held(answer)
            if not wait or not held:
                raise WujiRefused(answer, verb=args[0] if self.history else "")
            if started is None:
                print(f"ccwuji {answer.get('verb', args[0])}: waiting for a held lock: {held}", file=sys.stderr)
                started = self.clock.monotonic()
            faulted = self._await_lock(cwd, started, expires, faulted)

    def _time_left(self, verb, timeout, expires, deadline, held):
        if expires is None:
            return timeout
        left = expires - self.clock.monotonic()
        if left <= 0:
            raise WujiRefused({"verb": verb, "ok": False, "outcome": "timeout", "exit": None,
                               "lines": [f"folders lock still held after {deadline:g} s: {held}"], "kept": True})
        return min(timeout, left) if timeout is not None else left

    def _await_lock(self, cwd, started, expires, faulted):
        elapsed = self.clock.monotonic() - started
        if self.fault_log is not None and not faulted and elapsed >= self.bound:
            faulted = True
            try:
                append_fault(self.files, self.clock, self.fault_log, tool="ccdan", version=dan_version(),
                             reason="lock-wait", folder=str(cwd), minutes_lost=elapsed / 60)
            except OSError:
                pass
        self.clock.sleep(5 if expires is None else min(5, max(0, expires - self.clock.monotonic())))
        return faulted

    def _argv(self, args, actor, key):
        argv = [self.binary, *args, "--json"]
        if actor is not None:
            argv.extend(("--actor", actor))
        if key is not None:
            argv.extend(("--key", key))
        return argv

    def _invoke(self, verb, argv, cwd, env, timeout):
        try:
            result = self.proc.run(argv, cwd=str(cwd), capture="both", stdin=b"", env=env, timeout=timeout)
        except ProcessError as error:
            if timeout is not None and error.timeout is not None:
                raise WujiRefused({"verb": verb, "ok": False, "outcome": "timeout", "exit": None,
                                   "lines": [str(error)], "kept": True}) from error
            if not self.files.exists(cwd):
                raise JjError(f"no folder at {cwd}") from error
            if self.history and isinstance(error.__cause__, FileNotFoundError):
                raise JjError("ccwuji not found") from error
            raise JjError(f"ccwuji {verb}: {error}") from error
        return self._answer(verb, result)

    def _answer(self, verb, result):
        try:
            answer = json.loads(result.text())
        except ValueError:
            answer = None
        if not isinstance(answer, dict) or not self.history and (
            not isinstance(answer.get("ok"), bool)
            or not isinstance(answer.get("lines", []), list)
            or not all(isinstance(line, str) for line in answer.get("lines", []))
            or not isinstance(answer.get("outcome", ""), str)
        ):
            raise JjError(f"ccwuji {verb} exited {result.returncode}: {result.error_text().strip()}")
        if self.history and result.error_text().strip():
            answer.setdefault("stderr", result.error_text().strip())
        if verb == "save-push" and result.returncode and answer.get("ok") is True:
            raise WujiRefused({**answer, "ok": False, "exit": result.returncode, "outcome": "failed"})
        return answer

    def _clear_stale_lock(self, cwd):
        try:
            marker = self.files.read_text(Path(cwd) / ".git")
            if not marker.startswith("gitdir: "):
                return
            gitdir = Path(cwd) / marker.removeprefix("gitdir: ").strip()
            lock = gitdir / "index.lock"
            info = self.files.info(lock)
            if not (
                info.is_file
                and info.size == 0
                and self.files.read_text(gitdir / "HEAD").startswith("ref: refs/heads/req/")
            ):
                return
        except (FileError, TextError):
            return
        # Land reports the path as written by the worktree, relative to the caller.
        target = lock if self.history else lock.absolute()
        try:
            result = self.proc.run(
                ["/usr/sbin/lsof", str(target)], cwd=None if self.history else str(cwd),
                env=self.env, capture="both", stdin=None if self.history else b""
            )
        except ProcessError as error:
            problem = str(error)
        else:
            if result.returncode == 0:
                return
            if result.returncode == 1 and not result.stderr:
                try:
                    if self.files.info(lock) == info:
                        self.files.remove(lock, missing_ok=True)
                        print(f"removed stale {lock}: 0 bytes and no process holds it", file=sys.stderr)
                except FileError:
                    if self.history:
                        raise
                return
            problem = f"lsof exited {result.returncode}: {result.error_text().strip()}"
        if self.history:
            print(f"left {lock}: could not check whether a process holds it ({problem})", file=sys.stderr)

    def require_version(self, cwd, *, wait=True):
        return supported_version(self.command(["--version"], cwd, actor=None, wait=wait))

    def initialize(self, repo, base, integration, zones, *, remote="origin", checkpoint_remote: str | None = None,
                   root_files=(), build_dirs=(), replace: bool = False) -> dict:
        self.require_version(repo)
        extra = []
        if replace:
            try:
                config = json.loads(self.files.read_text(repo / ".git" / "wuji" / "config.json"))
            except FileError:
                config = {}
            extra = [*held_flags(config), "--replace"]
        return self.command(
            [
                "init",
                "--origin",
                base,
                "--integration",
                integration,
                "--remote",
                remote,
                *(["--checkpoint-remote", checkpoint_remote] if checkpoint_remote is not None else []),
                *_each("--zone", (f"{z}={','.join(paths)}" for z, paths in zones.items())),
                *_each("--root-file", root_files),
                *_each("--build-dir", build_dirs),
                "--require-land",
                "approval",
                "--require-publish",
                "|".join(PUBLISH_EVIDENCE),
                "--require-hotfix",
                "hotfix-tested",
                *extra,
            ],
            repo,
        )

    def install_guard(self, repo, chain=""):
        return self.command(["guard", "install", *(("--chain", chain) if chain else ())], repo)

    def zone_folder(self, repo, zone, folder, *, wait=True):
        self.require_version(repo, wait=wait)
        return self.command(["folder", "zone", zone, str(folder)], repo, wait=wait)

    def request_folder(self, repo, zone, name, folder, paths, *, partners=(), wait=True, version_checked=False):
        if not version_checked:
            self.require_version(repo)
        return self.command(
            ["folder", "request", zone, name, str(folder), "--paths", *paths, *_each("--with", partners)],
            repo,
            wait=wait,
        )

    def refresh(self, folder, partners=(), *, wait=True):
        return self.command(["folder", "refresh", str(folder), *_each("--with", partners)], folder, wait=wait)

    def release(self, folder):
        return self.command(["folder", "release", str(folder)], folder)

    def remove(self, repo, folder, *, drop=False, wait=True):
        return self.command(["folder", "remove", str(folder), *(("--drop",) if drop else ())], repo, wait=wait)

    def widen(self, folder, paths, *, wait=True):
        return self.command(["folder", "widen", str(folder), *paths], folder, wait=wait)

    def narrow(self, folder, *, wait=True):
        return self.command(["folder", "narrow", str(folder)], folder, wait=wait)

    def need(self, folder, paths, *, wait=True):
        return self.command(["need", *paths], folder, actor=None, wait=wait)

    def status(self, folder, *, wait=True):
        return self.command(["status"], folder, actor=None, wait=wait)

    def save(self, folder, paths, sentence):
        return self.command(["save", sentence, *_each("--path", paths)], folder, actor=None)

    def save_push(self, folder: Path, paths: tuple[str, ...] = (), sentence: str | None = None, *,
                  timeout: float = 600) -> dict:
        args = ["save-push", *([sentence] if sentence is not None else []), *_each("--path", paths)]
        return self.command(args, folder, actor=None, timeout=timeout, deadline=timeout)

    def commit_files(self, folder, paths, message, *, wait=True):
        return self.command(["commit-files", *paths, f"--message={message}"], folder, wait=wait)

    def join(self, folder, partners=(), *, wait=True):
        return self.command(["join", *_each("--with", partners)], folder, actor=None, wait=wait)

    def resolve(self, folder, *, zone=False):
        return self.command(["resolve"], folder, actor=OLD_STORED.made_by if zone else None)

    def squash(self, repo, zone, message=None, *, fix=None, without=(), wait=True):
        return self.command(
            [
                "squash",
                zone,
                *(("--fix", fix) if fix is not None else ()),
                *((f"--message={message}",) if message is not None else ()),
                *_each("--without", without),
            ],
            repo,
            wait=wait,
        )

    def withdraw(self, repo, zone):
        return self.command(["withdraw", zone], repo)

    def rereview(self, repo, approved, commit, *, wait=True):
        return self.command(["rereview", approved, commit], repo, wait=wait)

    def would_merge(self, repo, squash, partners=()):
        return self.command(["would-merge", squash, *_each("--with", partners)], repo)

    def add_evidence(self, repo, name, commit):
        return self.command(["evidence", "add", name, commit], repo)

    def list_evidence(self, repo: Path, commit: str) -> frozenset[str]:
        return frozenset(record["name"] for record in self.command(["evidence", "list", commit], repo)["records"])

    def land(self, repo, commit):
        return self.command(["land", commit], repo)

    def back_out(self, repo):
        return self.command(["back-out"], repo)

    def publish(self, repo, *, push=True):
        return self.command(["publish", *(() if push else ("--no-push",))], repo)

    def promote(self, repo: Path, branch: str, commit: str) -> dict:
        return self.command(["promote", branch, commit], repo)

    def after_publish(self, repo, published, movers):
        return self.command(
            ["after-publish", *((published,) if published else ()), *_each("--move", movers)], repo, wait=False
        )
