from __future__ import annotations

host: object


def cut_partners(team: Team, zone: str, wo: str, partners: list[str]) -> list[str]:
    bookmark = host.ensure_zone_branch(team, zone)
    if record_set := host.zone_set(team, zone):
        partners = host.set_partners(team, zone, record_set["members"], partners, joining=False)
    for word in partners:
        if commits := host.own_zone_work(team, zone, word):
            host.die(f"partner {word} contains unjoined work of {zone}: {', '.join(commits[:3])}; "
                     "cut without that partner or once that work has joined", host.GATE)
    if conflict := host.partner_merge_conflicts(team, bookmark, partners):
        word, files = conflict
        host.die(f"wo-cut {wo}: partner {word} conflicts in {', '.join(files)}", host.GATE)
    return partners
