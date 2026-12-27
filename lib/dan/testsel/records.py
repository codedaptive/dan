"""Recognize test records."""
import re


SUMMARY = re.compile(r"^zone-test: (?:PASS|FAIL|HUNG|BROKEN) \(exit .*?\); record (\S+)\s*$", re.M)


def record_paths(text: str) -> list[str]:
    """The record paths on text's zone-test summary lines, in order, each once."""
    return list(dict.fromkeys(SUMMARY.findall(text)))
