# security_findings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def security_findings(folder):
    """The security findings in request folder `folder`'s guard file: the zone tool's review_findings items of kind
    "security", in its order; [] when there are none. A damaged guard file raises whatever review_findings raises, so
    the caller keeps the folder rather than lose a finding."""
    return [f for f in zone_tool().review_findings(folder) if f.get("kind") == "security"]
