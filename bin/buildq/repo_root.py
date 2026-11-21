"""Where the commands live: BIN is the folder of the entry scripts and ROOT is the checkout."""
from pathlib import Path

BIN = Path(__file__).resolve().parent.parent
ROOT = BIN.parent
