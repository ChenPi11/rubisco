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

"""Windows pseudo-terminal implementation."""

from __future__ import annotations

import os

# winpty is only installed on Windows.
# pylint: disable=import-error
from winpty import PtyProcess  # pyright: ignore[reportMissingImports]

from rubisco.config import DEFAULT_CHARSET
from rubisco.lib.pty.base import BasePty

__all__ = ["WindowsPty"]

_DEFAULT_ROWS = 24
_DEFAULT_COLS = 80
_READ_BUFSIZE = 65536
_DISABLED_FD = -1


class WindowsPty(BasePty):
    """A pseudo-terminal pair on Windows using ConPTY or WinPTY."""

    def __init__(self) -> None:
        """Prepare a Windows pseudo-terminal."""
        self._process: PtyProcess | None = None
        self._rows = _DEFAULT_ROWS
        self._cols = _DEFAULT_COLS

    @property
    def owns_process(self) -> bool:
        """Windows PTYs start the child process themselves."""
        return True

    @property
    def master_fd(self) -> int:
        """Get the disabled master file descriptor."""
        return _DISABLED_FD

    @property
    def slave_fd(self) -> int:
        """Get the disabled slave file descriptor."""
        return _DISABLED_FD

    def spawn(self, cmd: str, *, cwd: str) -> None:
        """Start a shell command attached to the pseudo-terminal.

        Args:
            cmd (str): The shell command to execute.
            cwd (str): The working directory of the child process.

        """
        shell = os.environ.get("COMSPEC", "cmd.exe")
        self._process = PtyProcess.spawn(  # pyright: ignore[reportUnknownMemberType]
            [shell, "/d", "/s", "/c", cmd],
            cwd=cwd,
            dimensions=(self._rows, self._cols),
        )

    def read(self, size: int = _READ_BUFSIZE) -> bytes | None:
        """Read from the master side. Return None on EOF."""
        if self._process is None:
            return None
        while True:
            try:
                text = self._process.read(size)
            except (EOFError, OSError):
                return None
            if text:
                return text.encode(DEFAULT_CHARSET, errors="replace")
            if not self._process.isalive():
                return None

    def resize(self, rows: int, cols: int) -> None:
        """Set the terminal window size."""
        self._rows = rows
        self._cols = cols
        if self._process is not None:
            self._process.setwinsize(rows, cols)

    def wait(self) -> int:
        """Wait for the child process and return its exit status."""
        if self._process is None:
            return -1
        return self._process.wait()

    def terminate(self) -> None:
        """Terminate the child process."""
        if self._process is not None:
            self._process.terminate(force=True)

    def close_slave(self) -> None:
        """Close the slave side (managed internally by the Windows PTY)."""

    def close(self) -> None:
        """Close the pseudo-terminal."""
        if self._process is None:
            return
        process, self._process = self._process, None
        process.close()
