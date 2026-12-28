from dan.hooks.words.substitution_scan import SubstitutionScan


def heredoc_texts(cmd: str) -> list[str | None]:
    scan = SubstitutionScan(cmd)
    scan.code(nested=False)
    return [None if literal else scan.cmd[start:end] for _, start, end, literal in scan.bodies]
