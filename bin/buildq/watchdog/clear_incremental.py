import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "lib"), str(ROOT / "share"), str(ROOT / "bin")]
from buildq.wiring import local_ports
from dan.buildq.queue_dir import queue_dir
from dan.buildq.watchdog.clear_incremental import clear_incremental
from dan.buildq.watchdog.manifests import manifests

if __name__ == "__main__":
    ports = local_ports(ROOT)
    clear_incremental(ports, manifests(ports), queue_dir(ports))
