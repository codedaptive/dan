"""module_prepared: a fixture's state built once per (test module, fixture) and restored for each later test.

A fixture calls it as `yield from _prepared.module_prepared(request, tmp_path_factory, build, kept)`, with
`_prepared = importlib.import_module("land-v55-module-prepared")`. The first test of a key runs on the state as built
at <base>/live. When more than one collected test in that module uses the fixture, the build is copied to <base>/prepared
before the first test, and each later test gets live replaced by a fresh copy of it, so it sees the built state and
nothing an earlier test wrote. The root stays the same resolved path because jj workspaces and git worktrees record
absolute paths: a copy elsewhere would point back at the original. The runners also run this file as a script, so
importing it only defines names.
"""
import contextlib
import copy
import shutil

_built = {}


def _fresh(value):
    """The cached build value for one test: a tuple item by item, every other value copied, so a test's edits to a box,
    dict or list stay its own."""
    if isinstance(value, tuple):
        return tuple(_fresh(item) for item in value)
    return copy.copy(value)


def _users(request):
    """How many collected tests in the requesting module use the fixture being set up."""
    return sum(1 for item in request.session.items
               if getattr(item, "module", None) is request.module and request.fixturename in item.fixturenames)


def module_prepared(request, tmp_path_factory, build, kept=None):
    """Yield build(live)'s value for one test, live fixed per (module, fixture); kept(root), when given, is a context
    manager wrapping the build and each test."""
    kept = kept or (lambda root: contextlib.nullcontext())
    key = (request.module, request.fixturename)
    if key in _built:
        base, value = _built[key]
        live = base / "live"
        shutil.rmtree(live)
        shutil.copytree(base / "prepared", live)
    else:
        base = tmp_path_factory.mktemp(request.fixturename).resolve()
        live = base / "live"
        live.mkdir()
        with kept(live):
            value = build(live)
        if _users(request) > 1:
            shutil.copytree(live, base / "prepared")
        _built[key] = base, value
    with kept(live):
        yield _fresh(value)
