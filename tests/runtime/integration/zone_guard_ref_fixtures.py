PRIOR = "The prior line is frozen"
ZONE = "may not move its zone ref"


def one_ref_rule(stderr: str, parts: tuple) -> None:
    for shown, hidden in ((PRIOR, ZONE), (ZONE, PRIOR)):
        if shown in parts:
            assert hidden not in stderr
