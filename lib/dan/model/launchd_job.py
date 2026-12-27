import os
from collections.abc import Mapping, Sequence


def launchd_job(label: str, arguments: Sequence[str], home: str | os.PathLike, *,
                path_lead: Sequence[str] = (), path_tail: str = "/usr/bin:/bin:/usr/sbin:/sbin",
                env: Mapping[str, str] | None = None, keys: Mapping[str, object] | None = None) -> dict:
    return {
        "Label": label,
        "ProgramArguments": list(arguments),
        "EnvironmentVariables": {
            **(env or {}),
            "PATH": ":".join([*path_lead, "/opt/homebrew/bin", f"{home}/.local/bin", path_tail]),
        },
        "ProcessType": "Interactive",
        **(keys or {}),
    }
