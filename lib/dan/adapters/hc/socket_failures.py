import json
from contextlib import contextmanager

from dan.model.errors import TerminalError


@contextmanager
def socket_failures(path):
    try:
        yield
    except OSError as error:
        raise TerminalError("core_unreachable", f"{path}: {error}") from error
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise TerminalError("bad_reply", f"{path} answered a line that is not JSON: {error}") from error
