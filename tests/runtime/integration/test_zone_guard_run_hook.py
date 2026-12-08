"""run_hook: what `subprocess.run([python3, <hook script>, *args], text=True, capture_output=True)` gives, at a
fraction of the cost, for share/claude-hooks/zone-guard.py, harness-guard.py and review-record.py.

Why: a hook test's time is the hook's import (about a second on a loaded machine), not its work (a millisecond). A warm
parent (zygote) per script and env imports the hook's package once (zone_guard/config.py and harness_guard/config.py
read the environment and HOME at import) and forks a fresh child per call, so per-process module state
(zone_ref_subcommand.py's _SET_ON_LINE, harness_guard/inner_target.py's _judged budget) starts fresh as in a real hook
process. A zygote whose import fails is not used: that key runs the plain subprocess. warm() says whether a live zygote
serves a script and env, so a test can prove the warm path served its calls.
"""
import atexit
from collections import OrderedDict
import locale
import marshal
import os
import subprocess
import sys

_KEEP = 4   # zygotes kept warm; files that pass a fresh tmp_path in env per case make one-shot keys
_zygotes: OrderedDict = OrderedDict()

_ZYGOTE = r'''
import atexit, marshal, os, runpy, sys, tempfile

def zygote(script):
    sys.argv = [script]
    if not sys.flags.safe_path:
        sys.path[0] = os.path.dirname(os.path.realpath(script))
    proto_in, proto_out = os.fdopen(os.dup(0), "rb"), os.fdopen(os.dup(1), "wb")
    null = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1):
        os.dup2(null, fd)
    os.close(null)
    streams = [(s.encoding, s.errors) for s in (sys.stdin, sys.stdout, sys.stderr)]
    try:
        runpy.run_path(script, run_name="__hook_zygote__")
    except BaseException:
        proto_out.write(b"0")
        return
    proto_out.write(b"1")
    proto_out.flush()
    while header := proto_in.read(8):
        args, data, cwd = marshal.loads(proto_in.read(int.from_bytes(header)))
        files = [tempfile.TemporaryFile() for _ in range(3)]
        files[0].write(data)
        files[0].seek(0)
        for stream in (proto_out, sys.stdout, sys.stderr, sys.__stdout__, sys.__stderr__):
            stream.flush()
        pid = os.fork()
        if pid == 0:
            child(script, args, cwd, files, streams, (proto_in, proto_out))
        rc = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
        out, err = (file.seek(0) or file.read() for file in files[1:])
        [file.close() for file in files]
        reply = marshal.dumps((rc, out, err))
        proto_out.write(len(reply).to_bytes(8) + reply)
        proto_out.flush()

def child(script, args, cwd, files, streams, protocol):
    code = 1
    try:
        for stream in protocol:
            stream.close()
        os.chdir(cwd)
        for fd, file in enumerate(files):
            os.dup2(file.fileno(), fd)
            file.close()
        std = [open(fd, mode, buffering, encoding, errors, "\n", closefd=False)
               for fd, mode, buffering, (encoding, errors) in zip((0, 1, 2), "rww", (-1, -1, 1), streams)]
        sys.stdin, sys.stdout, sys.stderr = sys.__stdin__, sys.__stdout__, sys.__stderr__ = std
        sys.argv = [script, *args]
        code = run(script)
    finally:
        os._exit(code)

def run(script):
    try:
        runpy.run_path(script, run_name="__main__")
        code = 0
    except SystemExit as stop:
        code = exit_code(stop.code)
    except BaseException as error:
        tb = error.__traceback__
        while tb is not None and tb.tb_frame.f_code.co_filename != script:
            tb = tb.tb_next
        sys.excepthook(type(error), error, tb or error.__traceback__)
        code = 1
    atexit._run_exitfuncs()
    sys.stdout.flush()
    sys.stderr.flush()
    return code

def exit_code(code):
    if code is None or isinstance(code, int):
        return code or 0
    print(code, file=sys.stderr)
    return 1

zygote(sys.argv[1])
'''


def run_hook(script, args=(), *, input: str, env: dict) -> subprocess.CompletedProcess:
    argv = [sys.executable, str(script), *args]
    zygote = _zygote(str(script), env)
    if zygote is None:
        return subprocess.run(argv, input=input, env=env, text=True, capture_output=True)
    encoding = "utf-8" if sys.flags.utf8_mode else locale.getencoding()
    request = marshal.dumps(([str(arg) for arg in args], input.encode(encoding), os.getcwd()))
    zygote.stdin.write(len(request).to_bytes(8) + request)
    zygote.stdin.flush()
    rc, out, err = marshal.loads(zygote.stdout.read(int.from_bytes(zygote.stdout.read(8))))
    return subprocess.CompletedProcess(argv, rc, _text(out, encoding), _text(err, encoding))


def warm(script, env: dict) -> bool:
    return (zygote := _zygotes.get((str(script), frozenset(env.items())))) is not None and zygote.poll() is None


def _text(data: bytes, encoding: str) -> str:
    # subprocess's text mode: decode strictly, then universal newlines
    return data.decode(encoding).replace("\r\n", "\n").replace("\r", "\n")


def _zygote(script: str, env: dict) -> subprocess.Popen | None:
    key = (script, frozenset(env.items()))
    if key in _zygotes:
        _zygotes.move_to_end(key)
        return _zygotes[key]
    zygote = subprocess.Popen([sys.executable, "-c", _ZYGOTE, script], env=env, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    zygote = zygote if zygote.stdout.read(1) == b"1" else _close(zygote)
    _zygotes[key] = zygote
    if len(_zygotes) > _KEEP:
        _close(_zygotes.popitem(last=False)[1])
    return zygote


def _close(zygote: subprocess.Popen | None) -> None:
    if zygote is not None:
        zygote.stdin.close()
        zygote.stdout.close()
        zygote.wait()


@atexit.register
def _close_all() -> None:
    while _zygotes:
        _close(_zygotes.popitem()[1])
