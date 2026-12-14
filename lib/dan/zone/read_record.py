"""A test record's contents, or None when there is none."""
import json

from dan.zone.record_path import record_path


def read_record(root, key="", *, ports):
    path = record_path(root, key)
    return json.loads(ports.files.read_text(path)) if ports.files.exists(path) else None
