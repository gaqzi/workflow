"""A program run in a pseudo-terminal that a test types into and reads from.

Readiness is a signal, never a sleep: wait_for polls the program's own
output until the text shows, up to a timeout, and says what it saw when it
does not.
"""

import fcntl
import os
import pty
import select
import struct
import subprocess
import termios
import time

import pytest

ROWS = 24
COLUMNS = 80


class TtySession:
    def __init__(self, argv, env, cwd, columns=COLUMNS):
        try:
            master, slave = pty.openpty()
        except OSError as error:
            pytest.skip(
                f"cannot open a pseudo-terminal ({error}); the agent sandbox "
                "allows none: run these tests once outside the sandbox"
            )
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, columns, 0, 0))
        self._master = master
        self._seen = ""
        self._process = subprocess.Popen(
            argv,
            env=env,
            cwd=cwd,
            stdin=slave,
            stdout=slave,
            stderr=slave,
            start_new_session=True,
        )
        os.close(slave)

    def wait_for(self, text, timeout=10):
        deadline = time.monotonic() + timeout
        while text not in self._seen:
            left = deadline - time.monotonic()
            assert left > 0, f"never saw {text!r}; saw {self._seen[-400:]!r}"
            self._read(left)

    def seen(self):
        return self._seen

    def running(self):
        return self._process.poll() is None

    def send(self, text):
        os.write(self._master, text.encode())

    def wait_exit(self, timeout=10):
        deadline = time.monotonic() + timeout
        while self._process.poll() is None:
            left = deadline - time.monotonic()
            assert left > 0, f"still running; saw {self._seen[-400:]!r}"
            self._read(min(left, 0.2))
        return self._process.returncode

    def close(self):
        if self._process.poll() is None:
            self._process.kill()
            self._process.wait()
        os.close(self._master)

    def _read(self, timeout):
        ready, _, _ = select.select([self._master], [], [], timeout)
        if not ready:
            return
        try:
            self._seen += os.read(self._master, 4096).decode(errors="replace")
        except OSError:
            self._seen += ""
