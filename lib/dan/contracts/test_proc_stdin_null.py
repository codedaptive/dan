# codechi:test zit
import os

import pytest


@pytest.mark.skipif(os.name == "nt", reason="POSIX file descriptors")
def test_start_job_stdin_null(processes):
    read_fd, write_fd = os.pipe()
    saved_stdin = os.dup(0)
    try:
        os.dup2(read_fd, 0)
        pid = processes.proc.start_job(processes.stdin_reader, stdin_null=True)
        processes.children.append(pid)
        assert processes.proc.wait(pid, timeout=10) == 0
        assert processes.proc.read_output(pid) == b"eof\n"
    finally:
        os.dup2(saved_stdin, 0)
        os.close(saved_stdin)
        os.close(read_fd)
        os.close(write_fd)
