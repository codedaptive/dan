# loop_processes: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def loop_processes(program: Path) -> dict[Path, list[int]]:
    """Group the process IDs of the codeteam2 run loops whose program is `program` by resolved manifest path; session
    processes, shell parents and loops of another checkout's codeteam2 do not match."""
    processes = {}
    pattern = re.compile(r"\s*(\d+)\s+(?:(?:\S*/)?[Pp]ython[\d.]*(?:\s+-\S+)*\s+)?"
                         r"((?:\S*/)?codeteam2)\s+run\s+(.+?)\s*")
    program = program.resolve()
    listing = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True, check=True)
    for line in listing.stdout.splitlines():
        if (match := pattern.fullmatch(line)) and Path(match[2]).expanduser().resolve() == program:
            manifest = Path(match[3]).expanduser().resolve()
            processes.setdefault(manifest, []).append(int(match[1]))
    return processes
