"""Where the commands live, for code that moved from bin/ into this package: BIN is the folder of the entry scripts
(what `Path(__file__).resolve().parent` was in them) and ROOT is the checkout (what `.parent.parent` was)."""
from pathlib import Path

BIN = Path(__file__).resolve().parent.parent
ROOT = BIN.parent
