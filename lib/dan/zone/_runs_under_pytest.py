from dan.zone.is_helper_module import PROGRAM, TEST_FUNCTION


def _runs_under_pytest(path, *, ports):
    try:
        text = ports.files.read_text(path, errors="replace")
    except OSError:
        return False
    return not PROGRAM.search(text) and bool(TEST_FUNCTION.search(text))
