from dan.hooks.words.substitution_scan import SubstitutionScan


def heredoc_texts(cmd: str, *, include_quoted: bool = False) -> list[str | None]:
    scan = SubstitutionScan(cmd)
    scan.code(nested=False)
    return [scan.cmd[start:end] if include_quoted or not literal else None for _, start, end, literal in scan.bodies]
