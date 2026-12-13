# -*- mode: python -*-
# vi: set ft=python :

# Copyright (C) 2024-2025 The C++ Plus Project.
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

"""Base interface for pseudo-terminals."""

from __future__ import annotations

import abc

__all__ = ["BasePty"]


class BasePty(abc.ABC):
    """A pseudo-terminal pair."""

    @property
    def owns_process(self) -> bool:
        """Whether spawn() starts the child process itself."""
        return False

    def spawn(self, cmd: str, *, cwd: str) -> None:
        """Start a child process attached to the pseudo-terminal.

        Args:
            cmd (str): The shell command to execute.
            cwd (str): The working directory of the child process.

        Raises:
            NotImplementedError: If the pseudo-terminal does not manage its
                own process.

        """
        _ = (cmd, cwd)
        raise NotImplementedError

    def wait(self) -> int:
        """Wait for the spawned child process.

        Returns:
            int: The exit status of the child process.

        Raises:
            NotImplementedError: If the pseudo-terminal does not manage its
                own process.

        """
        raise NotImplementedError

    def terminate(self) -> None:
        """Terminate the spawned child process.

        Raises:
            NotImplementedError: If the pseudo-terminal does not manage its
                own process.

        """
        raise NotImplementedError

    @property
    @abc.abstractmethod
    def master_fd(self) -> int:
        """Get the master file descriptor."""

    @property
    @abc.abstractmethod
    def slave_fd(self) -> int:
        """Get the slave file descriptor."""

    @abc.abstractmethod
    def read(self, size: int = 65536) -> bytes | None:
        """Read from the master side. Return None on EOF."""

    @abc.abstractmethod
    def resize(self, rows: int, cols: int) -> None:
        """Set the terminal window size."""

    @abc.abstractmethod
    def close_slave(self) -> None:
        """Close the slave side."""

    @abc.abstractmethod
    def close(self) -> None:
        """Close the pseudo-terminal."""
