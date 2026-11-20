"""How many of a unit's change reviews count against its three tries (SPEC-tatertot-stage4 §4.2).

Only "counted" reviews that FAILed count: join and resume reviews review lines the unit was not
asked to redo, and a FAIL whose findings are all security ones is recorded but never counted
(rule 12: a security finding never stops work). Unit names compare with whitespace collapsed.
"""


def counted_fails(reviews, unit) -> int:
    """The number of counted, non-security FAIL entries for unit in the guard file's reviews."""
    name = " ".join(str(unit).split())
    return sum(1 for r in reviews if isinstance(r, dict)
               and " ".join(str(r.get("unit")).split()) == name
               and r.get("review") == "counted" and r.get("verdict") == "FAIL"
               and not r.get("security"))
