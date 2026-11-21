"""A test record's contents, or None when there is none."""
import json

from zone_tool.record_path import record_path


def read_record(root, key=""):
    path = record_path(root, key)
    return json.loads(path.read_text()) if path.exists() else None
