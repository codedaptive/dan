from collections.abc import Mapping

from dan.manifest.assistants_by_name import assistants_by_name
from dan.manifest.tab import Tab
from dan.model.is_backporter import is_backporter
from dan.model.is_director import is_director
from dan.model.team import Session


def tab_of(session: Session, manifest: Mapping) -> str:
    assistants = assistants_by_name(manifest)
    row = assistants.get(session.key, {})
    if session.key == "orc" or (session.key in assistants and is_backporter(session.key, row)):
        return Tab.ORC
    if is_director(row) or str(row.get("role", "")).lower() == "designer":
        return Tab.LEADS
    if session.kind == "lane":
        return session.key
    return Tab.STAFF
