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

"""Disabled pseudo-terminal for unsupported platforms."""

from __future__ import annotations

from rubisco.lib.l10n import _
from rubisco.lib.pty.base import BasePty
from rubisco.shared.ktrigger import IKernelTrigger, call_ktrigger

__all__ = ["UnsupportedPty"]

_DISABLED_FD = -1


class UnsupportedPty(BasePty):
    """A disabled pseudo-terminal on unsupported platforms."""

    def __init__(self) -> None:
        """Disable TTY support and warn the user."""
        call_ktrigger(
            IKernelTrigger.on_warning,
            message=_(
                "Pseudo-terminals are not supported on this platform."
                " TTY capture is disabled.",
            ),
        )

    def spawn(self, cmd: str, *, cwd: str) -> None:
        """Reject process ownership on unsupported platforms.

        Args:
            cmd (str): The shell command to execute.
            cwd (str): The working directory of the child process.

        Raises:
            NotImplementedError: Always, because pseudo-terminals are not
                supported.

        """
        _ = (cmd, cwd)
        raise NotImplementedError

    def wait(self) -> int:
        """Reject waiting on unsupported platforms.

        Raises:
            NotImplementedError: Always, because pseudo-terminals are not
                supported.

        """
        raise NotImplementedError

    def terminate(self) -> None:
        """Reject terminating on unsupported platforms.

        Raises:
            NotImplementedError: Always, because pseudo-terminals are not
                supported.

        """
        raise NotImplementedError

    @property
    def master_fd(self) -> int:
        """Get the disabled master file descriptor."""
        return _DISABLED_FD

    @property
    def slave_fd(self) -> int:
        """Get the disabled slave file descriptor."""
        return _DISABLED_FD

    def read(self, size: int = 65536) -> bytes | None:
        """Read from the disabled master side, always reaching EOF."""
        _ = size

    def resize(self, rows: int, cols: int) -> None:
        """Ignore terminal window size changes."""
        _ = (rows, cols)

    def close_slave(self) -> None:
        """Close the disabled slave side."""

    def close(self) -> None:
        """Close the disabled pseudo-terminal."""
