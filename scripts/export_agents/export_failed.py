"""ExportFailed: a build step found the catalog or the mapping unusable; the export exits 1 and writes nothing."""


class ExportFailed(Exception):
    """Raised with one line saying what is wrong; export_bundle prints it and returns 1."""
