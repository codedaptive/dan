# disk_floor_gib: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Its own file though only disk_check uses it: remote_free_gib and floor_clean_command sit between them in load order.
# Above aimodel's 35 GiB replay stop, with room for one validation build's growth.
DISK_FLOOR_GIB = 60
