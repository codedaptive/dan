from collections.abc import Callable


def missing_env_clause(state: str, fields: dict, current: Callable[[], dict]) -> dict:
    fields = fields.copy()
    code = fields.get("exit")
    if state != "broken" and fields.get("result") != "FAIL" and not (isinstance(code, int) and code != 0):
        return fields
    missing = fields["env_missing"] if "env_missing" in fields else current().get("env_missing")
    if missing:
        clause = "missing env: " + ", ".join(sorted(missing))
        fields["reason"] = f"{fields['reason']}; {clause}" if fields.get("reason") else clause
    return fields
