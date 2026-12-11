"""write_bundle: puts a built bundle in place: staged in a temp folder beside it, then moved in file by file."""
import shutil
import tempfile
from pathlib import Path

KEPT = "mapping.toml"


def write_bundle(out: Path, files: dict[str, str]) -> None:
    """Writes files (bundle path -> text) under out. Each file is written to a temp folder beside out, then renamed
    into place (an unchanged file is left as it is); files under out the build lacks are removed, except
    mapping.toml, and so are folders left empty."""
    out = Path(out)
    stage = Path(tempfile.mkdtemp(prefix=f".{out.name}.", dir=out.parent))
    for name, text in files.items():
        (stage / name).parent.mkdir(parents=True, exist_ok=True)
        (stage / name).write_text(text)
    for name, text in files.items():
        target = out / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if not (target.is_file() and target.read_text() == text):
            (stage / name).replace(target)
    for path in sorted(out.rglob("*"), reverse=True):
        name = path.relative_to(out).as_posix()
        if path.is_file() and name not in files and name != KEPT:
            path.unlink()
        elif path.is_dir() and not any(path.iterdir()):
            path.rmdir()
    shutil.rmtree(stage)
