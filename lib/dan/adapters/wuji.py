"""Dan's ccwuji JSON boundary. Every child goes through the injected process port."""
import json
import sys
from pathlib import Path

from dan.model.errors import FileError, JjError, ProcessError, TextError, WujiRefused
from dan.model.wuji import PUBLISH_EVIDENCE, supported_version
from dan.ports.clock import Clock
from dan.ports.files import Files
from dan.ports.proc import Proc


def _each(option, values):
    return [arg for value in values for arg in (option, value)]


class Wuji:
    def __init__(self, proc: Proc, files: Files, clock: Clock, *, binary: str, env: dict[str, str]):
        self.proc, self.files, self.clock = proc, files, clock
        self.binary = binary
        self.env = dict(env)

    def _call(self, cwd, *args, team=True, wait=True):
        argv = [self.binary, *args, "--json"]
        if team:
            argv.extend(("--actor", "codeteam-land"))
        env = self.env if wait else {**self.env, "WUJI_FOLDERS_WAIT_SECS": "0"}
        self._clear_stale_lock(cwd)
        announced = False
        while True:
            try:
                result = self.proc.run(argv, cwd=str(cwd), capture="both", stdin=b"", env=env)
            except ProcessError as error:
                if not self.files.exists(cwd):
                    raise JjError(f"no folder at {cwd}") from error
                raise JjError(f"ccwuji {args[0]}: {error}") from error
            try:
                answer = json.loads(result.text())
            except ValueError:
                answer = None
            if (not isinstance(answer, dict) or not isinstance(answer.get("ok"), bool)
                    or not isinstance(answer.get("lines", []), list)
                    or not all(isinstance(line, str) for line in answer.get("lines", []))
                    or not isinstance(answer.get("outcome", ""), str)):
                raise JjError(f"ccwuji {args[0]} exited {result.returncode}: {result.error_text().strip()}")
            if answer["ok"]:
                return answer
            answer.setdefault("verb", args[0])
            answer.setdefault("outcome", "failed")
            held = next((line for line in answer.get("lines", ()) if ".lock is held by" in line), None)
            if not wait or not held:
                raise WujiRefused(answer)
            if not announced:
                print(f"ccwuji {answer['verb']}: waiting for a held lock: {held}", file=sys.stderr)
                announced = True
            self.clock.sleep(5)

    def _clear_stale_lock(self, cwd):
        try:
            marker = self.files.read_text(Path(cwd) / ".git")
            if not marker.startswith("gitdir: "):
                return
            gitdir = Path(cwd) / marker.removeprefix("gitdir: ").strip()
            lock = gitdir / "index.lock"
            info = self.files.info(lock)
            if not (info.is_file and info.size == 0
                    and self.files.read_text(gitdir / "HEAD").startswith("ref: refs/heads/req/")):
                return
            result = self.proc.run(["/usr/sbin/lsof", str(lock.absolute())], cwd=str(cwd),
                                   env=self.env, capture="both", stdin=b"")
            if result.returncode == 1 and not result.stderr and self.files.info(lock) == info:
                self.files.remove(lock, missing_ok=True)
                print(f"removed stale {lock}: 0 bytes and no process holds it", file=sys.stderr)
        except (FileError, TextError, ProcessError):
            # Uncertain ownership leaves the lock in place for Wuji to adjudicate.
            return

    def require_version(self, cwd, *, wait=True):
        return supported_version(self._call(cwd, "--version", team=False, wait=wait))

    def initialize(self, repo, base, integration, zones, *, remote="origin", root_files=(), build_dirs=()):
        self.require_version(repo)
        return self._call(repo, "init", "--origin", base, "--integration", integration, "--remote", remote,
                          *_each("--zone", (f"{z}={','.join(paths)}" for z, paths in zones.items())),
                          *_each("--root-file", root_files), *_each("--build-dir", build_dirs),
                          "--require-land", "approval", "--require-publish", "|".join(PUBLISH_EVIDENCE),
                          "--require-hotfix", "hotfix-tested")

    def install_guard(self, repo, chain=""):
        return self._call(repo, "guard", "install", *(("--chain", chain) if chain else ()))

    def zone_folder(self, repo, zone, folder, *, wait=True):
        self.require_version(repo, wait=wait)
        return self._call(repo, "folder", "zone", zone, str(folder), wait=wait)

    def request_folder(self, repo, zone, name, folder, paths, *, partners=(), wait=True):
        self.require_version(repo)
        return self._call(repo, "folder", "request", zone, name, str(folder), "--paths", *paths,
                          *_each("--with", partners), wait=wait)

    def refresh(self, folder, partners=(), *, wait=True):
        return self._call(folder, "folder", "refresh", str(folder), *_each("--with", partners), wait=wait)

    def release(self, folder):
        return self._call(folder, "folder", "release", str(folder))

    def remove(self, repo, folder, *, drop=False, wait=True):
        return self._call(repo, "folder", "remove", str(folder), *(("--drop",) if drop else ()), wait=wait)

    def widen(self, folder, paths, *, wait=True):
        return self._call(folder, "folder", "widen", str(folder), *paths, wait=wait)

    def narrow(self, folder, *, wait=True):
        return self._call(folder, "folder", "narrow", str(folder), wait=wait)

    def need(self, folder, path, *, wait=True):
        return self._call(folder, "need", path, team=False, wait=wait)

    def status(self, folder, *, wait=True):
        return self._call(folder, "status", team=False, wait=wait)

    def save(self, folder, paths, sentence):
        return self._call(folder, "save", sentence, *_each("--path", paths), team=False)

    def commit_files(self, folder, paths, message, *, wait=True):
        return self._call(folder, "commit-files", *paths, f"--message={message}", wait=wait)

    def join(self, folder, partners=()):
        return self._call(folder, "join", *_each("--with", partners), team=False)

    def resolve(self, folder, *, zone=False):
        return self._call(folder, "resolve", team=zone)

    def squash(self, repo, zone, message=None, *, fix=None, wait=True):
        return self._call(repo, "squash", zone, *(("--fix", fix) if fix is not None else ()),
                          *((f"--message={message}",) if message is not None else ()), wait=wait)

    def withdraw(self, repo, zone):
        return self._call(repo, "withdraw", zone)

    def rereview(self, repo, approved, commit, *, wait=True):
        return self._call(repo, "rereview", approved, commit, wait=wait)

    def would_merge(self, repo, squash, partners=()):
        return self._call(repo, "would-merge", squash, *_each("--with", partners))

    def add_evidence(self, repo, name, commit):
        return self._call(repo, "evidence", "add", name, commit)

    def land(self, repo, commit):
        return self._call(repo, "land", commit)

    def back_out(self, repo):
        return self._call(repo, "back-out")

    def publish(self, repo, *, push=True):
        return self._call(repo, "publish", *(() if push else ("--no-push",)))

    def after_publish(self, repo, published, movers):
        return self._call(repo, "after-publish", *((published,) if published else ()),
                          *_each("--move", movers), wait=False)
