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

"""Test the disabled pseudo-terminal implementation."""

from rubisco.lib.pty.unsupported import UnsupportedPty


class TestUnsupportedPty:
    """Test the disabled pseudo-terminal."""

    def test_disables_tty_without_raising(self) -> None:
        """Test that the disabled PTY is safe to use."""
        pty_dev = UnsupportedPty()

        if pty_dev.master_fd != -1 or pty_dev.slave_fd != -1:
            raise AssertionError
        if pty_dev.read() is not None:
            raise AssertionError

        pty_dev.resize(24, 80)
        pty_dev.close_slave()
        pty_dev.close()
