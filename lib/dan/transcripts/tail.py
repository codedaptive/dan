"""Decoding and JSON Lines parsing for bounded transcript reads."""
import json
import re


def _split_lines(text: str) -> list[str]:
    lines = re.split(r"\r\n|\r|\n", text)
    if not lines[-1]:
        lines.pop()
    return lines


def tail_lines(data: bytes) -> list[str]:
    """Keep partial edge lines, dropping invalid UTF-8 bytes at a cut or within a line."""
    return _split_lines(data.decode("utf-8", "ignore"))


def decoded(lines):
    """Yield valid JSON values in the supplied order, skipping malformed lines."""
    for line in lines:
        try:
            yield json.loads(line)
        except ValueError:
            continue


def parse_lines(chunk):
    """Keep JSON objects only. Byte JSON supports BOM and UTF-16/32, unlike the state scan."""
    return [rec for rec in decoded(_split_lines(chunk) if isinstance(chunk, str) else chunk.splitlines())
            if isinstance(rec, dict)]
