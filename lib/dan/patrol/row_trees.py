"""row_trees: the work trees that the rows of the lanes' ledgers name."""
from collections.abc import Callable
from pathlib import Path

from dan.manifest.landing import landing as is_landing
from dan.policy.ledger import tree_tokens

from .ledger_rows import ledger_rows


def row_trees(ports, t, lanes, *, held=frozenset(), stage: Callable[[str], object] | None = None,
              strict: bool = False) -> frozenset[Path]:
    """The trees of every ledger row whose stage passes stage (every row when it is None), for each lane not in held;
    none on a team that does not land with codeteam-land. A row is "name · stage · ids"; its trees are
    ports.ledger.lead_paths of the name and its ids. strict is ledger_rows' strict."""
    if not is_landing(t):
        return frozenset()
    return frozenset(
        Path(p)
        for n, r in lanes.items()
        if n not in held
        for name, st, ids in ledger_rows(ports.files, ports.ledger.ledger_dir(t, n, r) / ".ledger.md", strict=strict)
        if stage is None or stage(st)
        for p in ports.ledger.lead_paths(t, n, [name, *tree_tokens(ids)])
    )
