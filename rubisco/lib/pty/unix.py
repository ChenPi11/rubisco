# -*- mode: python -*-
# vi: set ft=python :

# Copyright (C) 2024-2026 The C++ Plus Project.
# This file is part of the Rubisco.
#
# Rubisco is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published
# by the Free Software Foundation, either version 3 of the License,
# or (at your option) any later version.
#
# Rubisco is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""Unix pseudo-terminal implementation."""

from __future__ import annotations

import errno
import fcntl
import os
import pty
import struct
import termios

from rubisco.lib.pty.base import BasePty

__all__ = ["UnixPty"]

_CLOSED_FD = -1
_READ_BUFSIZE = 65536
# struct winsize: rows, cols, xpixel, ypixel.
_WINSIZE_FORMAT = "HHHH"


class UnixPty(BasePty):
    """A pseudo-terminal pair on Unix-like systems."""

    def __init__(self) -> None:
        """Open a new pseudo-terminal pair."""
        self._master_fd, self._slave_fd = pty.openpty()

    def spawn(self, cmd: str, *, cwd: str) -> None:
        """Reject process ownership; the caller starts the child process.

        Args:
            cmd (str): The shell command to execute.
            cwd (str): The working directory of the child process.

        Raises:
            NotImplementedError: Always, because Unix PTYs only provide
                file descriptors.

        """
        _ = (cmd, cwd)
        raise NotImplementedError

    def wait(self) -> int:
        """Reject waiting; the caller owns the child process.

        Raises:
            NotImplementedError: Always, because Unix PTYs only provide
                file descriptors.

        """
        raise NotImplementedError

    def terminate(self) -> None:
        """Reject terminating; the caller owns the child process.

        Raises:
            NotImplementedError: Always, because Unix PTYs only provide
                file descriptors.

        """
        raise NotImplementedError

    @property
    def master_fd(self) -> int:
        """Get the master file descriptor."""
        return self._master_fd

    @property
    def slave_fd(self) -> int:
        """Get the slave file descriptor."""
        return self._slave_fd

    def read(self, size: int = _READ_BUFSIZE) -> bytes | None:
        """Read from the master side. Return None on EOF."""
        try:
            data = os.read(self._master_fd, size)
        except OSError as exc:
            # Linux reports EIO when the last slave descriptor is closed.
            if exc.errno == errno.EIO:
                return None
            raise
        if not data:
            return None
        return data

    def resize(self, rows: int, cols: int) -> None:
        """Set the terminal window size."""
        fcntl.ioctl(
            self._slave_fd,
            termios.TIOCSWINSZ,
            struct.pack(_WINSIZE_FORMAT, rows, cols, 0, 0),
        )

    def close_slave(self) -> None:
        """Close the slave side."""
        if self._slave_fd == _CLOSED_FD:
            return
        os.close(self._slave_fd)
        self._slave_fd = _CLOSED_FD

    def close(self) -> None:
        """Close the pseudo-terminal."""
        self.close_slave()
        if self._master_fd == _CLOSED_FD:
            return
        os.close(self._master_fd)
        self._master_fd = _CLOSED_FD
