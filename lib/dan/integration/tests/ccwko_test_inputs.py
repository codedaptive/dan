from collections.abc import Iterator
from contextlib import contextmanager
import hashlib
import importlib
import io
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
import zipfile


_ARTIFACTS = Path("/Users/bob/devlop/team-dan/creator/wko-1481")
_WHEEL = _ARTIFACTS / "inputs/ccwkolib-0.1.0-cp311-abi3-macosx_11_0_arm64.whl"
_WHEEL_SHA256 = "be9ad05862c02212cf105eddeb63f052f23db55266e371339e540a9b5448da68"
_EXE = _ARTIFACTS / "ccwko-8e6064a"
_EXE_SHA256 = "253ceb1ca47e0a0eeae949b7f14f3841f03c8861ab4531bc8c4eddbca2060fc7"
_MODULES = ("ccwkolib", "ccwkolib.ccwkolib")
_MEMBERS = ("ccwkolib/__init__.py", "ccwkolib/ccwkolib.abi3.so")
_PROJECT = Path(__file__).resolve().parents[4]


def _verified(path: Path, sha256: str) -> bytes:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise RuntimeError(f"sha256 mismatch: {path}")
    return data


def _import_pinned(root: Path) -> None:
    with patch.object(sys, "dont_write_bytecode", True):
        for name, member in zip(_MODULES, _MEMBERS):
            origin = importlib.import_module(name).__file__
            if Path(origin).resolve() != root / member:
                raise RuntimeError(f"{name} imported from {origin}, not from the pinned wheel")


@contextmanager
def ccwko_test_inputs() -> Iterator[None]:
    wheel = _verified(_WHEEL, _WHEEL_SHA256)
    _verified(_EXE, _EXE_SHA256)
    loaded = [name for name in _MODULES if name in sys.modules]
    if loaded:
        raise RuntimeError(f"imported before the pinned binding: {loaded}")
    with tempfile.TemporaryDirectory(prefix=".ccwko-test-", dir=_PROJECT) as directory:
        root = Path(directory)
        with zipfile.ZipFile(io.BytesIO(wheel)) as archive:
            for member in _MEMBERS:
                target = root / member
                target.parent.mkdir(exist_ok=True)
                target.write_bytes(archive.read(member))
        search = os.pathsep.join(filter(None, (directory, os.environ.get("PYTHONPATH"))))
        with patch.dict(os.environ, {"CCWKO_EXE": str(_EXE), "PYTHONPATH": search}):
            sys.path.insert(0, directory)
            try:
                _import_pinned(root)
                yield
            finally:
                sys.path.remove(directory)
                for name in _MODULES:
                    sys.modules.pop(name, None)
