from collections.abc import Mapping


def clean_make_env(env: Mapping[str, str]) -> dict[str, str]:
    return {key: value for key, value in env.items() if key not in ("MAKEFILES", "CODETEAM_HOME")}
