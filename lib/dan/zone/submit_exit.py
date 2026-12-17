"""The exit of `zone-tool job submit --wait` for a job its wait has ended."""
from collections.abc import Mapping




def submit_exit(code: int, job: Mapping, environ: Mapping[str, str], *, ports) -> int:
    return code or (0 if job.get("exit") == 0 else 1)
