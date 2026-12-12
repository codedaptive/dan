"""All teams share the same patrol instructions."""
from . import patrol


def patrol_text(t) -> str:
    """Return the instructions that accompany patrol findings."""
    return patrol.TEXT
