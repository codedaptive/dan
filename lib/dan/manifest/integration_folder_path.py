import posixpath

from dan.manifest.reader import landing_root
from dan.model.integration_folder import INTEGRATION_FOLDER


def integration_folder_path(m, stem: str) -> str:
    return posixpath.join(landing_root(m, stem), INTEGRATION_FOLDER)
