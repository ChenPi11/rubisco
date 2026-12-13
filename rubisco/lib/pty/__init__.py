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

"""Platform independent pseudo-terminal support."""

from __future__ import annotations

import importlib.util
import sys

from rubisco.lib.pty.base import BasePty

# Unix pseudo-terminals only need these POSIX modules. This covers Linux,
# macOS, the BSDs, Cygwin and other Unix-like systems.
PTY_SUPPORTED = all(
    importlib.util.find_spec(module) is not None
    for module in ("fcntl", "pty", "termios")
)

if PTY_SUPPORTED:
    from rubisco.lib.pty.unix import UnixPty as Pty
elif sys.platform == "win32" and importlib.util.find_spec("winpty") is not None:
    from rubisco.lib.pty.windows import WindowsPty as Pty

    PTY_SUPPORTED = True
else:
    from rubisco.lib.pty.unsupported import UnsupportedPty as Pty

__all__ = ["PTY_SUPPORTED", "BasePty", "Pty"]
