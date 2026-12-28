from dan.manifest.tab_label import tab_label


def herdr_labels(team: str, tab: str) -> dict[str, str]:
    return {"herdr.space": team, "herdr.tab": tab_label(team, tab)}
