import shlex
from pathlib import Path

from dan.model.errors import ProcessError
from dan.zone._target_check_command import _target_check_command


def _check_paths(root, d, *, ports):
    """DIR's paths, expanding root forms to sorted matches per non-empty CODETEAM_OWNS entry.

    None means empty owns at the root: pass no paths to the command. An empty
    list means owns entries matched nothing: skip ZONE_CHECK_CMD rather than check everything.
    Non-root DIRs are returned as given.
    """
    if ports.files.resolve(root / (d or ".")) != ports.files.resolve(root):
        return [d]
    owns = [e for e in ports.env.get("CODETEAM_OWNS", "").split(":") if e]
    if not owns:
        return None
    return [m for e in owns for m in sorted(ports.matches(root, e))]


def _check_command(root, d, wo, *, ports):
    """(argv, shown, text) for ZONE_CHECK_CMD with DIR's paths as shell positional arguments, else
    the product's `make check` with no arguments. Empty argv skips unmatched owns; None means
    no gate, including when ZONE_CHECK=0. text is the shell text the checker identity is taken from:
    ZONE_CHECK_CMD itself, or what `make -n` says `make check` would run.
    """
    if ports.env.get("ZONE_CHECK", "1") == "0":
        return None
    if text := ports.env.get("ZONE_CHECK_CMD"):
        paths = _check_paths(root, d, ports=ports)
        if paths == []:
            return [], text, text
        args = paths or []
        if wo is not None and args:
            args.extend(["--wo", wo])
        shown = text + " " + shlex.join(args) if args else text
        return ["sh", "-c", text + ' "$@"', "zone-check", *args], shown, text
    r = ports.proc.run(["make", "-n", "--no-print-directory", "check"], cwd=str(root), env=ports.env, stdin=None)
    if r.returncode == 0 or "No rule to make target" not in r.error_text():
        return ["make", "--no-print-directory", "check"], "make --no-print-directory check", r.text()
    return None


def check_command(root: Path, d: str | None, base: str, target: str | None,
                  wo: str | None, *, ports) -> tuple[list[str], str, str] | None:
    """_check_command's answer with no target; with one, the cross check of base (the normalized DIR), or None
    (no gate) when ZONE_CHECK=0. A cross check's text is its shell-quoted argv and the toolchain `rustc -vV` reports
    in root."""
    if target is None:
        return _check_command(root, d, wo, ports=ports)
    if ports.env.get("ZONE_CHECK", "1") == "0":
        return None
    argv, shown = _target_check_command(base, target, ports=ports)
    return argv, shown, shown + "\n" + _toolchain(root, ports=ports)


def _toolchain(root, *, ports):
    """`rustc -vV` in root, or a placeholder when rustc is missing or fails."""
    try:
        r = ports.proc.run(["rustc", "-vV"], cwd=str(root), env=ports.env, stdin=None)
    except ProcessError:
        return "# rustc: none"
    return r.text() if r.returncode == 0 else "# rustc: none"
