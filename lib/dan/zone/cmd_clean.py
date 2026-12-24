from dan.paths.folder_bytes import folder_bytes
from dan.zone.cmd_clean_tree import clean_tree
from dan.zone.ports import Ports
from dan.zone.usage_error import usage_error


def cmd_clean(args: list[str], *, ports: Ports) -> int:
    match args:
        case [root]:
            return clean_tree(root, folder_bytes, ports=ports)
        case _:
            usage_error("usage: zone-tool clean <zone root>")
