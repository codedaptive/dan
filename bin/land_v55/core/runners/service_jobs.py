# service_jobs: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# The entry imports this too; the line here lets scripts/interface_extract.py, which reads one file at a
# time, see the runner_labels.PREFIX this file uses.
from dan.model import jobs as runner_labels


def service_jobs(team: Team) -> list[tuple[str, str, Path, Path]]:
    return [(f"{prefix}.{team.manifest.stem}", subcommand,
             plist_path(team).with_name(f"{prefix}.{team.manifest.stem}.plist"), team.dir / f"{subcommand}.log")
            for prefix, subcommand in ((f"{runner_labels.PREFIX}.codeteam-land", "queue-run"),
                                       (f"{runner_labels.PREFIX}.codeteam-recheck", "recheck-run"),
                                       (f"{runner_labels.PREFIX}.codeteam-validate", "validate-run"))]
