import os
import shlex
import subprocess
from pathlib import Path

from zone_tool._target_check_command import _target_check_command


def _check_paths(root, d):
    """DIR's paths, expanding root forms to sorted matches per non-empty CODETEAM_OWNS entry.

    None means empty owns at the root: pass no paths to the command. An empty
    list means owns entries matched nothing: skip ZONE_CHECK_CMD rather than check everything.
    Non-root DIRs are returned as given.
    """
    import glob
    if (root / (d or ".")).resolve() != root.resolve():
        return [d]
    owns = [e for e in os.environ.get("CODETEAM_OWNS", "").split(":") if e]
    if not owns:
        return None
    return [m for e in owns for m in sorted(glob.glob(e, root_dir=root))]


def _check_command(root, d, wo):
    """(argv, shown, text) for ZONE_CHECK_CMD with DIR's paths as shell positional arguments, else
    the product's `make check` with no arguments. Empty argv skips unmatched owns; None means
    no gate, including when ZONE_CHECK=0. text is the shell text the checker identity is taken from:
    ZONE_CHECK_CMD itself, or what `make -n` says `make check` would run.
    """
    if os.environ.get("ZONE_CHECK", "1") == "0":
        return None
    if text := os.environ.get("ZONE_CHECK_CMD"):
        paths = _check_paths(root, d)
        if paths == []:
            return [], text, text
        args = paths or []
        if wo is not None and args:
            args.extend(["--wo", wo])
        shown = text + " " + shlex.join(args) if args else text
        return ["sh", "-c", text + ' "$@"', "zone-check", *args], shown, text
    r = subprocess.run(["make", "-n", "--no-print-directory", "check"], cwd=root, capture_output=True, text=True)
    if r.returncode == 0 or "No rule to make target" not in r.stderr:
        return ["make", "--no-print-directory", "check"], "make --no-print-directory check", r.stdout
    return None


def check_command(root: Path, d: str | None, base: str, target: str | None,
                  wo: str | None) -> tuple[list[str], str, str] | None:
    """_check_command's answer with no target; with one, the cross check of base (the normalized DIR), or None
    (no gate) when ZONE_CHECK=0. A cross check's text is its shell-quoted argv and the toolchain `rustc -vV` reports
    in root."""
    if target is None:
        return _check_command(root, d, wo)
    if os.environ.get("ZONE_CHECK", "1") == "0":
        return None
    argv, shown = _target_check_command(base, target)
    return argv, shown, shown + "\n" + _toolchain(root)


def _toolchain(root):
    """`rustc -vV` in root, or a placeholder when rustc is missing or fails."""
    try:
        r = subprocess.run(["rustc", "-vV"], cwd=root, capture_output=True, text=True)
    except FileNotFoundError:
        return "# rustc: none"
    return r.stdout if r.returncode == 0 else "# rustc: none"
