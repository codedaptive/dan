"""Pure overlays for the last deck render; data collection and layout never run on a frame.

The names below are the ones app (and the render tests, for strip) read from the package; each lives in the file
named after it.
"""
from ._gauge import FPS
from .cells import cells
from .enabled import enabled
from .frame import frame
from .frame_cells import frame_cells
from .state import State
from .strip import strip
