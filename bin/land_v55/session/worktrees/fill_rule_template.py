from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _zone_name(spec):
    if spec.get("name"):
        return spec["name"]
    if spec.get("path"):
        return host.Path(spec["path"]).name
    return spec.get("glob", "")


def fill_rule_template(t, text):
    """The bundle's rule text with this team's {{team}}, {{repo}}, {{base_branch}}, {{checkout}} and {{zones}}."""
    zones = ", ".join(f"`{_zone_name(spec)}`" for spec in t.lane_specs) or "none yet"
    values = {"team": t.product, "repo": t.repo_name, "base_branch": t.base, "checkout": str(t.repo), "zones": zones}
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text
