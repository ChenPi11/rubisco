# -*- mode: python -*-
# vi: set ft=python :

# Copyright (C) 2025-2026 The C++ Plus Project.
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

"""Rubisco extension repository (RUXR) API."""

from rubisco.ruxr import (
    Dependence,
    PackageMetadata,
    PackageVersion,
    ReleaseEntry,
    ReleaseIndex,
    RUXRRepository,
    get_repositories,
    repository_names,
)

__all__ = [
    "Dependence",
    "PackageMetadata",
    "PackageVersion",
    "RUXRRepository",
    "ReleaseEntry",
    "ReleaseIndex",
    "get_repositories",
    "repository_names",
]
