"""Put this checkout's bin and share modules on the test import path."""
from pathlib import Path
import sys

BIN = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(BIN.parent / "share"))
sys.path.insert(0, str(BIN))
