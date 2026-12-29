class FeatureStoreFault(Exception):
    """The feature store failed or a record was read only in part."""

    exit_code = 5
