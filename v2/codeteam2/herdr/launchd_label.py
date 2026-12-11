"""The launchd label of a herdr session's server job."""
import sys
from pathlib import Path

# herdr/__init__.py imports this module before herdr_ensure_server puts share/ on the path.
if (share := str(Path(__file__).resolve().parents[3] / "share")) not in sys.path:
    sys.path.insert(0, share)
from codeteam_runner_jobs import LABEL_PREFIX


def launchd_label(session: str, prefix: str = LABEL_PREFIX) -> str:
    # The prefixes come from codeteam_runner_jobs, never written out (SPEC-launchd-labels §1.3).
    # Escaping underscores as well as other bytes keeps distinct session names distinct.
    return f"{prefix}.codeteam2.herdr." + "".join(
        chr(byte) if byte in b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.-"
        else f"_{byte:02x}" for byte in session.encode("utf-8")
    )
