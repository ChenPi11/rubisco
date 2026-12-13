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

"""Test the Unix pseudo-terminal implementation."""

import subprocess
import sys

import pytest

from rubisco.lib.pty import PTY_SUPPORTED, Pty

if not PTY_SUPPORTED:
    pytest.skip("Pseudo-terminals are not supported.", allow_module_level=True)

_CHILD_CODE = "import sys; print(sys.stdout.isatty())"


class TestUnixPty:
    """Test the Unix pseudo-terminal implementation."""

    def test_child_sees_tty(self) -> None:
        """Test that the child process sees a TTY."""
        pty_dev = Pty()
        try:
            pty_dev.resize(24, 80)
            proc = subprocess.Popen(  # noqa: S603
                [sys.executable, "-c", _CHILD_CODE],
                stdin=subprocess.DEVNULL,
                stdout=pty_dev.slave_fd,
                stderr=pty_dev.slave_fd,
            )
            pty_dev.close_slave()

            chunks: list[bytes] = []
            while (data := pty_dev.read()) is not None:
                chunks.append(data)
            proc.wait()

            output = b"".join(chunks)
            if proc.returncode != 0 or b"True" not in output:
                raise AssertionError
        finally:
            pty_dev.close()
