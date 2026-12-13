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

"""Version numbering analysis and comparison module."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Self, overload

if TYPE_CHECKING:
    from collections.abc import Sequence

__all__ = ["Version"]


class Version:
    """Version analyzer."""

    major: int
    minor: int
    patch: int
    pre: str
    build: str

    @overload
    def __init__(self, version: str) -> None: ...

    @overload
    def __init__(self, version: Self) -> None: ...

    @overload
    def __init__(self, version: tuple[int, int, int]) -> None: ...

    @overload
    def __init__(self, version: tuple[int, int, int, str]) -> None: ...

    @overload
    def __init__(self, version: tuple[int, int, int, str, str]) -> None: ...

    def __init__(
        self,
        version: (
            str
            | Self
            | tuple[int, int, int]
            | tuple[int, int, int, str]
            | tuple[int, int, int, str, str]
            | Sequence[int | str]
        ),
    ) -> None:
        """Initialize the version analyzer.

        Args:
            version (str | Version | tuple | Iterable[int | str]): The version
                string or tuple. If a tuple, it should be in the form of
                (major, minor, patch, pre-release[optional], build[optional]).

        """
        self.major = 0
        self.minor = 0
        self.patch = 0
        self.pre = ""
        self.build = ""

        if isinstance(version, str):
            self._analyze(version)
        elif isinstance(version, Version):
            self.major = version.major
            self.minor = version.minor
            self.patch = version.patch
            self.pre = version.pre
            self.build = version.build
        else:
            self.major = int(version[0])
            self.minor = int(version[1])
            self.patch = int(version[2])
            self.pre = str(version[3]) if len(version) > 3 else ""  # noqa: PLR2004
            self.build = str(version[4]) if len(version) > 4 else ""  # noqa: PLR2004

    def _analyze(self, version: str) -> None:
        """Analyze the version string.

        Args:
            version (str): The version string.

        """
        match = re.match(
            r"(\d+)\.(\d+)\.(\d+)(?:-(\w+))?(?:\+(\w+))?",
            version,
        )
        if match:
            self.major = int(match.group(1))
            self.minor = int(match.group(2))
            self.patch = int(match.group(3))
            self.pre = match.group(4) or ""
            self.build = match.group(5) or ""

    def __str__(self) -> str:
        """Get the version string.

        Returns:
            str: The version string.

        """
        verstr = f"{self.major}.{self.minor}.{self.patch}"
        if self.pre:
            verstr += f"-{self.pre}"
        if self.build:
            verstr += f"+{self.build}"
        return verstr

    def __format__(self, format_spec: str) -> str:
        """Format the version string.

        Args:
            format_spec (str): The format spec.

        Returns:
            str: The formatted version string.

        """
        return self.__str__()

    def __repr__(self) -> str:
        """Get the instance representation.

        Returns:
            str: The version string.

        """
        return f"Version({self!s})"

    def __eq__(self, other: Self | object) -> bool:
        """Compare two versions for equality.

        Args:
            other (Version | object): The other version.

        Returns:
            bool: True if equal, False otherwise.

        """
        if not isinstance(other, Version):
            return False

        return (
            self.major == other.major
            and self.minor == other.minor
            and self.patch == other.patch
            and self.pre == other.pre
            and self.build == other.build
        )

    def __ne__(self, other: object) -> bool:
        """Compare two versions for inequality.

        Args:
            other (Version): The other version.

        Returns:
            bool: True if not equal, False otherwise.

        """
        return not self.__eq__(other)

    def __lt__(  # pylint: disable=R0911 # noqa: C901 PLR0911
        self,
        other: Self,
    ) -> bool:
        """Compare two versions for less than.

        Args:
            other (Version): The other version.

        Returns:
            bool: True if less than, False otherwise.

        """
        if self.major < other.major:
            return True
        if self.major > other.major:
            return False

        if self.minor < other.minor:
            return True
        if self.minor > other.minor:
            return False

        if self.patch < other.patch:
            return True
        if self.patch > other.patch:
            return False

        if self.pre and not other.pre:
            return True
        if not self.pre and other.pre:
            return False

        if self.pre < other.pre:
            return True
        if self.pre > other.pre:
            return False

        return False

    def __le__(self, other: Self) -> bool:
        """Compare two versions for less than or equal.

        Python cannot derive '<=' from '__lt__' and '__eq__', so it
        must be implemented explicitly.

        Args:
            other (Version): The other version.

        Returns:
            bool: True if less than or equal, False otherwise.

        """
        return self < other or self == other

    def __gt__(self, other: Self) -> bool:
        """Compare two versions for greater than.

        Args:
            other (Version): The other version.

        Returns:
            bool: True if greater than, False otherwise.

        """
        return other < self

    def __ge__(self, other: Self) -> bool:
        """Compare two versions for greater than or equal.

        Args:
            other (Version): The other version.

        Returns:
            bool: True if greater than or equal, False otherwise.

        """
        return not self < other

    def __hash__(self) -> int:
        """Get the hash of the version.

        Returns:
            int: The hash of the version.

        """
        return hash((self.major, self.minor, self.patch, self.pre, self.build))
