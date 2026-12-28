"""The landing exercise's isolated home, child environment and build-queue launcher."""
import os
import shutil
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[3]
KEPT = ("USER", "LOGNAME", "SHELL", "LANG", "LC_ALL", "LC_CTYPE", "TERM")


def environment(root: Path, ccwko: Path) -> dict[str, str]:
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(SOURCE / "lib"))
    from dan.paths.wuji import ccwuji_binary

    ccwuji = shutil.which(ccwuji_binary(os.path.expanduser, os.path.exists))
    if ccwuji is None:
        raise SystemExit("ccwuji is unavailable at the path used by the Wuji port")
    local_bin = root / "home/.local/bin"
    local_bin.mkdir(parents=True)
    (local_bin / "ccwuji").symlink_to(ccwuji)
    (local_bin / "ccwko").symlink_to(ccwko)
    (local_bin / "python3").symlink_to(sys.executable)
    (root / "tmp").mkdir()
    _write_launcher(root / "start-runner", root / "buildq-runner.log")
    env = {key: os.environ[key] for key in KEPT if key in os.environ}
    env.update(HOME=str(root / "home"), PATH=f"{local_bin}:/usr/bin:/bin:/usr/sbin:/sbin",
               TMPDIR=str(root / "tmp"),
               PYTHONDONTWRITEBYTECODE="1", GIT_CONFIG_NOSYSTEM="1", CODETEAM_QUEUE_DIR=str(root / "queue"),
               CODETEAM_BUILDQ_LAUNCH=str(root / "start-runner"), CODETEAM_BUILDQ_IDLE_EXIT="5")
    for role in ("AUTHOR", "COMMITTER"):
        env[f"GIT_{role}_NAME"], env[f"GIT_{role}_EMAIL"] = "Test", "test@example.invalid"
    return env


def _write_launcher(launcher: Path, log: Path) -> None:
    launcher.write_text(
        f"#!{sys.executable}\nimport subprocess\n"
        f"log = open({str(log)!r}, 'a')\n"
        f"subprocess.Popen([{sys.executable!r}, {str(SOURCE / 'bin/codeteam-buildq')!r}], start_new_session=True,\n"
        "                 stdin=subprocess.DEVNULL, stdout=log, stderr=log)\n")
    launcher.chmod(0o755)
