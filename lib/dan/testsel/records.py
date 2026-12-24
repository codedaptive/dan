"""Recognize test records and decide when a unit record is insufficient."""
import re
from collections.abc import Iterable


SUMMARY = re.compile(r"^zone-test: (?:PASS|NO TESTS|FAIL|HUNG|BROKEN|REFUSED) \(exit .*?\); record (\S+)\s*$", re.M)


def record_paths(text: str) -> list[str]:
    """The record paths on text's zone-test summary lines, in order, each once."""
    return list(dict.fromkeys(SUMMARY.findall(text)))


def unit_record_refusal(wo: str, zone: str, tip: str, keys: Iterable[str] | None, commands: Iterable[str]) -> str:
    looked = ("the record keys could not be read" if keys is None
              else "looked under " + ", ".join(f"'{key}'" for key in keys))
    return "\n".join([
        f"REFUSED {wo}: the combined integration tests of a team with CODETEAM_KINDS_BY_NAME=1 run no "
        "unit tests; they take the lead's clean unit record instead.",
        f"No clean unit record for zone {zone} at {tip[:10]} ({looked}).",
        "In the work order's tree, with every change committed, run:",
        *commands,
        "Then land again.",
    ])
