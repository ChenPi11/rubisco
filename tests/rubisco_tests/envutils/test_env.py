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

"""Test rubisco.envutils.env module."""

import sys
import sysconfig
from pathlib import Path

from rubisco.envutils.env import RUEnvironment
from rubisco.envutils.env_type import EnvType


class TestRUEnvironment:
    """Test RUEnvironment."""

    def test_versioned_layout(self, tmp_path: Path) -> None:
        """Test the venv, modules and database paths."""
        env = RUEnvironment(tmp_path, EnvType.WORKSPACE)
        env_name = (
            f"{sys.implementation.name}"
            f"-{sys.version_info.major}.{sys.version_info.minor}"
            f"-{sysconfig.get_platform()}"
        )

        if env.venv_path != tmp_path / "env" / env_name:
            raise AssertionError
        if env.modules_path != tmp_path / "modules":
            raise AssertionError
        if env.db_file != tmp_path / "rubisco.db":
            raise AssertionError

    def test_exists_requires_modules_and_db(self, tmp_path: Path) -> None:
        """Test that exists() is independent of the Python version."""
        env = RUEnvironment(tmp_path, EnvType.WORKSPACE)
        if env.exists():
            raise AssertionError

        env.modules_path.mkdir()
        if env.exists():
            raise AssertionError

        env.db_file.touch()
        if not env.exists():
            raise AssertionError

    def test_add_to_path(self, tmp_path: Path) -> None:
        """Test that modules are added to sys.path."""
        env = RUEnvironment(tmp_path, EnvType.WORKSPACE)
        env.modules_path.mkdir()
        env.add_to_path()

        if str(env.modules_path.absolute()) not in sys.path:
            raise AssertionError
