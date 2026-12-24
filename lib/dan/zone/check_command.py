import shlex
from pathlib import Path

from dan.model.errors import ProcessError
from dan.paths.env_name import env_name
from dan.zone._target_check_command import _target_check_command


def _check_paths(root, d, *, ports):
    """DIR's paths, expanding root forms to sorted matches per non-empty CCDAN_OWNS entry.

    None means empty owns at the root: pass no paths to the command. An empty
    list means owns entries matched nothing: skip ZONE_CHECK_CMD rather than check everything.
    Non-root DIRs are returned as given.
    """
    if ports.files.resolve(root / (d or ".")) != ports.files.resolve(root):
        return [d]
    owns = [e for e in ports.env.get(env_name("CODETEAM_OWNS"), "").split(":") if e]
    if not owns:
        return None
    return [m for e in owns for m in sorted(ports.matches(root, e))]


def _check_args(root, d, wo, shared, *, ports):
    paths = _check_paths(root, d, ports=ports) if shared is None else shared
    return paths + ["--wo", wo] if paths and wo is not None else paths


def _check_command(root, d, wo, shared, *, ports):
    if ports.env.get("ZONE_CHECK", "1") == "0":
        return None
    if text := ports.env.get("ZONE_CHECK_CMD"):
        args = _check_args(root, d, wo, shared, ports=ports)
        if args == []:
            return [], text, text
        args = args or []
        shown = text + " " + shlex.join(args) if args else text
        return ["sh", "-c", text + ' "$@"', "zone-check", *args], shown, text
    r = ports.proc.run(["make", "-n", "--no-print-directory", "check"], cwd=str(root), env=ports.env, stdin=None)
    if r.returncode == 0 or "No rule to make target" not in r.error_text():
        return ["make", "--no-print-directory", "check"], "make --no-print-directory check", r.text()
    return None


def check_command(root: Path, d: str | None, base: str, target: str | None,
                  wo: str | None, *, shared: list[str] | None = None, ports) -> tuple[list[str], str, str] | None:
    if target is None:
        return _check_command(root, d, wo, shared, ports=ports)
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
