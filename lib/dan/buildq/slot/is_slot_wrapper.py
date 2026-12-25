from dan.buildq.slot.slot_always import SlotAlways
from dan.model.files import FilePath
from dan.ports.files import Files


def is_slot_wrapper(files: Files, path: FilePath) -> bool:
    resolved = files.resolve(path)
    if resolved.name == SlotAlways.TOOL:
        return True
    try:
        return SlotAlways.TOOL.encode() in files.read_bytes(resolved, limit=4096)
    except OSError:
        return False
