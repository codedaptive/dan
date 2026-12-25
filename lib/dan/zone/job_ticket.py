"""The form of a build-queue job's ticket: date, time and six hex digits."""
import re

TICKET = re.compile(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{6}")
