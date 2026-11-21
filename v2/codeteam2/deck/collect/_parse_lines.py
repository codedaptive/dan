"""_parse_lines: the JSON object records of a chunk of JSONL."""
import json


def _parse_lines(chunk):
    out = []
    for line in chunk.splitlines():
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict):
            out.append(rec)
    return out
