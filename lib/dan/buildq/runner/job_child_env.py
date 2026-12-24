from collections.abc import Mapping


def job_child_env(job: dict, runner_env: Mapping[str, str]) -> tuple[dict[str, str], list[str]]:
    env = {**job["env"]}
    missing = []
    for name in job.get("env_dropped") or []:
        if name in runner_env:
            env[name] = runner_env[name]
        else:
            missing.append(name)
    return env, sorted(missing)
