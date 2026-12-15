import os
import sys
from pathlib import Path

# A split installation keeps configuration here and runs the linked checkout's code.
_checkout = next(p.parent for p in Path(__file__).resolve().parents if p.name == "bin")
ROOT = Path(sys._xoptions.get("dan-root", _checkout))
if "dan-root" not in sys._xoptions and not (_checkout / "bin/dan").is_dir() and (_checkout / "lib").is_symlink():
    entry = (_checkout / "lib").resolve().parent / "bin" / Path(__file__).name
    os.execv(sys.executable, [sys.executable, "-X", f"dan-root={ROOT}", str(entry), *sys.argv[1:]])

from buildq.wiring import local_ports
from dan.paths.queue import queue_path
from dan.buildq.watchdog.clear_incremental import clear_incremental
from dan.buildq.watchdog.manifests import manifests

if __name__ == "__main__":
    ports = local_ports(ROOT)
    clear_incremental(ports, manifests(ports), queue_path(ports.env, ports.expand, lambda: ports.root))
