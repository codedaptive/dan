from dan.paths.env_name import env_name


def job_source_env(source: str | None) -> dict[str, str]:
    return {} if source is None else {env_name("CODETEAM_JOB_SOURCE"): source}
