from dan.manifest.tab import Tab
from dan.manifest.tab_of import tab_of


def tabs_in_use(team, obs, *, loop: bool) -> list[str]:
    tabs = [tab_of(s, team.data.manifest) for s in team.sessions() if obs[s.key][0] != "absent"]
    return [*tabs, Tab.TEAM] if loop else tabs
