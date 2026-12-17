# codechi:test zut
"""line_buffered_stdout line-buffers a stdout that can be reconfigured and leaves one that cannot alone."""

import io
import sys
from unittest.mock import patch

from dan.program.landing_publication import line_buffered_stdout


def test_file_stdout_becomes_line_buffered():
    raw = io.BytesIO()
    stdout = io.TextIOWrapper(raw, encoding="utf-8")
    assert stdout.line_buffering is False
    with patch.object(sys, "stdout", stdout):
        line_buffered_stdout()
        assert stdout.line_buffering is True
        print("one line")
        assert raw.getvalue() == b"one line\n"


def test_string_stdout_is_left_alone():
    stdout = io.StringIO("kept")
    stdout.seek(0, io.SEEK_END)
    with patch.object(sys, "stdout", stdout):
        line_buffered_stdout()
        assert sys.stdout is stdout
    assert stdout.getvalue() == "kept"
