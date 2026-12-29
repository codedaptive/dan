"""The feature port's refusals, mirrored from the shared model."""


class BadDependency(Exception):
    """An unknown sibling, a cycle, or an edge added to a finished child."""

    exit_code = 3


class AbsentParent(Exception):
    """The store holds no record of the named parent."""

    exit_code = 4


class FeatureStoreFault(Exception):
    """The feature store failed or a record was read only in part."""

    exit_code = 5
