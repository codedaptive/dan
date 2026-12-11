"""widen_once: widen a request folder before zone-tool's check or job submit reads its tree."""
from collections.abc import Mapping

from codeteam_jj_widen_request import jj_widen_request


def widen_once(root, environ: Mapping[str, str]) -> None:
    """Widen the request folder at root through jj_widen_request, whose own rules decide whether a widen runs."""
    jj_widen_request(root, environ)
