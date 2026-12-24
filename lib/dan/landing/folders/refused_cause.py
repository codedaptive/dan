def refused_cause(refused: list[str], failed: list[str]) -> str:
    causes = []
    if refused:
        causes.append("zone integration steps refused (a tool fault, not a red): " + "; ".join(refused))
    message = "zone integration steps did not pass"
    if failed:
        causes.append(message + ": " + ", ".join(failed))
    return "; ".join(causes) or message
