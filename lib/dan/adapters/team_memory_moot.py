from itertools import pairwise
from operator import itemgetter

from dan.adapters.moot.call_body import call_body
from dan.adapters.moot.moot_error import MootError
from dan.adapters.moot.moot_headers import MOOT_HEADERS
from dan.adapters.moot.moot_url import MOOT_URL
from dan.adapters.moot.next_fact_time import next_fact_time
from dan.adapters.moot.read_answer import read_answer
from dan.adapters.moot.reply_items import reply_items
from dan.adapters.moot.retire_read_back import retire_read_back
from dan.model.decision import Decision
from dan.model.errors import NetworkError
from dan.model.handoff import Handoff
from dan.model.milestone_status import MilestoneStatus
from dan.model.require_repo_handoff import require_repo_handoff
from dan.model.retire_outcome import RetireOutcome
from dan.model.team_memory_error import TeamMemoryError
from dan.ports.net import Net
from dan.ports.team_questions import TeamQuestions
from dan.timefmt.stamp import Stamp, stamp
from dan.timefmt.utc import utc_epoch

_TIMEOUT = 10
_FACT_FIELDS = ("subject", "state", "event_time", "fact_id", "predicate", "object")


def _fields(fact: dict) -> tuple[str, str, str]:
    predicate = fact["predicate"]
    return fact["event_time"][:10], predicate[3:] if predicate.startswith("by ") else "", fact["object"]


class MootTeamMemory:
    def __init__(self, net: Net, team: str, product: str, questions: TeamQuestions, *,
                 url: str = MOOT_URL, central: bool = False) -> None:
        self._central = central
        self._net = net
        self._url = url
        self._estate_id: str | None = None
        self._team = team
        self._decision = f"decision {team}"
        self._status = f"milestone status {team}"
        self._product = product
        self.ask = questions.ask
        self.close = questions.close
        self.open_questions = questions.open_questions
        self.used = questions.used
        self.stray_lines = questions.stray_lines

    def _post(self, tool: str, arguments: dict, *, structured: bool = False) -> dict:
        try:
            raw = self._net.post(self._url, call_body(tool, arguments), timeout=_TIMEOUT, headers=MOOT_HEADERS)
            reply = read_answer(raw)
        except NetworkError as exc:
            raise TeamMemoryError(str(exc)) from exc
        except MootError as exc:
            raise TeamMemoryError(f"{tool}: {exc}") from exc
        if not isinstance(reply.get("data"), dict):
            raise TeamMemoryError(f"{tool}: missing or invalid data object")
        return reply if structured else reply["data"]

    def _call(self, tool: str, *, structured: bool = False, **arguments: object) -> dict:
        if self._estate_id is None:
            estate_id = self._post("moot_estate_status", {}).get("estate_id")
            if not isinstance(estate_id, str) or not estate_id:
                raise TeamMemoryError("moot_estate_status: missing or invalid estate_id")
            self._estate_id = estate_id
        return self._post(tool, dict(arguments, estate_id=self._estate_id), structured=structured)

    def _items(self, tool: str, key: str | None, fields: tuple[str, ...], *,
               readable: dict | None = None, **arguments: object) -> list[dict]:
        return reply_items(tool, self._call(tool, **arguments), key, fields, readable=readable)

    def _timeline(self, subject: str) -> list[dict]:
        return sorted(self._items("moot_fact_timeline", "facts", ("event_time", "state", "predicate", "object"),
                                  subject=subject), key=itemgetter("event_time"))

    def _decision_facts(self) -> list[dict]:
        return self._items("moot_fact_search", "facts", _FACT_FIELDS, query=self._decision, limit=500)

    def _active(self, subject: str, predicate: str | None = None) -> list[dict]:
        return [f for f in self._items("moot_fact_search", "facts", _FACT_FIELDS, subject=subject, limit=500)
                if f["subject"] == subject and f["state"] == "active"
                and (predicate is None or f["predicate"] == predicate)]

    def _replace(self, subject: str, record: Decision | MilestoneStatus) -> list[RetireOutcome]:
        if isinstance(record, Decision):
            predicate = f"by {record.who}"
            old = self._active(subject)
            facts = old + self._decision_facts()
        else:
            predicate = self._status
            old = facts = self._active(subject, predicate)
        new, = self._items("moot_file_fact", None, ("fact_id",), subject=subject, predicate=predicate,
                           object=record.text, event_time=next_fact_time(record.date, facts))
        return retire_read_back(self._call, subject, old, new["fact_id"])

    def decide(self, decision: Decision) -> list[RetireOutcome]:
        decision.check()
        return self._replace(f"{self._decision} {decision.subject}", decision)

    def decisions(self, words: str = "", replaced: bool = False) -> list[Decision]:
        prefix = self._decision + " "
        terms = words.casefold().split()
        matches = []
        for fact in self._decision_facts():
            if fact["state"] != "active" or not fact["subject"].startswith(prefix):
                continue
            subject = fact["subject"][len(prefix):]
            if not all(term in subject.casefold() for term in terms):
                continue
            if replaced:
                matches.extend((old["event_time"], Decision(subject, *_fields(old), replaced=new["event_time"][:10]))
                               for old, new in pairwise(self._timeline(fact["subject"])) if old["state"] != "active")
            matches.append((fact["event_time"], Decision(subject, *_fields(fact))))
        matches.sort(key=itemgetter(0), reverse=True)
        return [decision for _, decision in matches]

    def set_milestone_status(self, status: MilestoneStatus) -> list[RetireOutcome]:
        return self._replace(self._team, status)

    def milestone_status(self) -> MilestoneStatus | None:
        latest = max(self._active(self._team, self._status), key=itemgetter("event_time"), default=None)
        return MilestoneStatus(*_fields(latest)) if latest is not None else None

    def _key(self, seat: str) -> str:
        return f"seat/{self._product}/{seat}/handoff"

    def write_handoff(self, handoff: Handoff) -> None:
        require_repo_handoff(self._central)
        key = self._key(handoff.seat)
        self._call("moot_file_memory", content=handoff.text, subject=key, location=key,
                   event_time=handoff.written_at)

    def handoff(self, seat: str) -> Handoff | None:
        require_repo_handoff(self._central)
        key = self._key(seat)
        hits = self._items("moot_memory_search", "results", ("memory_id", "subject"), query=key, limit=100)
        positions = {hit["memory_id"]: i for i, hit in enumerate(hits) if hit["subject"] == key}
        if not positions:
            return None
        memories = self._items("moot_memory_get", "memories", ("memory_id", "filed_at", "event_time", "content"),
                               readable={"filed_at": utc_epoch}, memory_ids=list(positions))
        if not memories:
            return None
        if any(m["memory_id"] not in positions for m in memories):
            raise TeamMemoryError("moot_memory_get: unrequested memory_id in memories")
        last = max(memories, key=lambda m: (m["filed_at"], positions[m["memory_id"]]))
        return Handoff(seat, stamp(utc_epoch(last["filed_at"]), Stamp.UTC), last["content"])
