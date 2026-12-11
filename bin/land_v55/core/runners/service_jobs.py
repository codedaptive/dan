# service_jobs: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# The entry imports this too; the line here lets scripts/interface_extract.py, which reads one file at a
# time, see the codeteam_runner_jobs.LABEL_PREFIX this file uses.
import codeteam_runner_jobs


def service_jobs(team: Team) -> list[tuple[str, str, Path, Path]]:
    return [(f"{prefix}.{team.manifest.stem}", subcommand,
             plist_path(team).with_name(f"{prefix}.{team.manifest.stem}.plist"), team.dir / f"{subcommand}.log")
            for prefix, subcommand in ((f"{codeteam_runner_jobs.LABEL_PREFIX}.codeteam-land", "queue-run"),
                                       (f"{codeteam_runner_jobs.LABEL_PREFIX}.codeteam-recheck", "recheck-run"),
                                       (f"{codeteam_runner_jobs.LABEL_PREFIX}.codeteam-validate", "validate-run"))]
