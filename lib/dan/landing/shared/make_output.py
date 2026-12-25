from dan.model.process import Result


def make_output(result: Result) -> str:
    """The stripped, non-empty lines of a make run's stdout, then of its stderr, joined with "; "."""
    lines = f"{result.text()}\n{result.error_text()}".splitlines()
    return "; ".join(line.strip() for line in lines if line.strip())
