import re
import shlex

from dan.buildq.slot.slot_always import SlotAlways
from dan.landing.shared.slot_tool_until_buildq import SlotToolUntilBuildq


class SlotRun:
    _PREFIX = "ccdan land slot:"
    STAMP = re.compile(rf"^{_PREFIX} (submitted|started|finished) ([0-9]+)$", re.M)

    @staticmethod
    def command(slot: str, shell_cmd: str, slot_class: str) -> str:
        def stamp(event: str) -> str:
            return f'printf "{SlotRun._PREFIX} {event} %s\\n" "$(date +%s)" >&2'

        child = f"{stamp('started')}; {shell_cmd}"
        return (
            f"{stamp('submitted')}; {SlotToolUntilBuildq.CLASS_ENV}={shlex.quote(slot_class)} "
            f"{shlex.quote(slot)} {SlotAlways.VERB} -- /bin/sh -c {shlex.quote(child)} ; "
            f"slot_rc=$?; printf '\\n' >&2; {stamp('finished')}; exit \"$slot_rc\""
        )

    @staticmethod
    def fault(rc: int, text: str) -> str | None:
        if rc not in (SlotAlways.QUEUE_FAULT, SlotAlways.REFUSED, SlotAlways.DEADLINE):
            return None
        if rc != SlotAlways.QUEUE_FAULT and SlotRun._started(text):
            return None
        return SlotRun.said(text)

    @staticmethod
    def said(text: str) -> str | None:
        return next((line.strip() for line in text.splitlines() if line.startswith(SlotAlways.PREFIX)), None)

    @staticmethod
    def label(said: str | None, stopped: bool) -> str:
        return "queue fault" + (", started and stopped" if stopped else "") + f": {said}"

    @staticmethod
    def _started(text: str) -> bool:
        return any(event == "started" for event, _ in SlotRun.STAMP.findall(text))

    @staticmethod
    def stopped(rc: int, text: str) -> bool:
        return SlotRun.fault(rc, text) is not None and SlotRun._started(text)

    @staticmethod
    def times(text: str) -> dict:
        stamps = {event: int(seconds) for event, seconds in SlotRun.STAMP.findall(text)}
        if len(stamps) != 3:
            return {}
        return {
            "queued": max(0, stamps["started"] - stamps["submitted"]),
            "ran": max(0, stamps["finished"] - stamps["started"]),
        }
