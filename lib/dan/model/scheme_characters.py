"""The characters a URL scheme is made of."""
from string import ascii_letters, digits

SCHEME_CHARACTERS = frozenset(ascii_letters + digits + "+.-")
