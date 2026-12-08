"""widen_once: widen a request folder before zone-tool's check or job submit reads its tree.

A folder with no .jj folder goes to jj_widen_request, whose own rules decide (it widens a git folder under
`[land] history = "ccwuji"`, with no widen_needed test). A jj request folder is widened only when
codeteam_jj.widen_needed says so: no widen record, or one that cannot be read; its own files, the manifest or the
working-copy commit changed since the last widen; or its own files or commit id cannot be read. A jj folder whose
record matches its own files, the manifest and the working-copy commit is left as it is, and so is a jj folder that
is not a request folder (no land record). zone-tool's skip rules are applied first, here, because widen_needed reads
no job or landing environment and runs jj for the own files."""
from collections.abc import Mapping
from pathlib import Path

import codeteam_jj
from codeteam_jj_widen_request import jj_widen_request


def widen_once(root, environ: Mapping[str, str]) -> None:
    """Widen the request folder at root through jj_widen_request, unless a rule below leaves it as it is.

    A jj folder is left as it is with no CODETEAM_MANIFEST (or an empty one), under the landing gate
    (CODETEAM_LANDING=1), inside a queued job (CODETEAM_BUILDQ_TICKET set, even empty), and when widen_needed is
    False."""
    if (Path(root) / ".jj").is_dir():
        if (not environ.get("CODETEAM_MANIFEST") or environ.get("CODETEAM_LANDING") == "1"
                or "CODETEAM_BUILDQ_TICKET" in environ or not codeteam_jj.widen_needed(Path(root))):
            return
    jj_widen_request(root, environ)
