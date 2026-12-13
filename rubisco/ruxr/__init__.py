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

"""Rubisco extension repository (RUXR) client.

Typical usage::

    from rubisco.ruxr import get_repositories

    for repo in get_repositories():
        for entry in repo.find(["srcpkg"]):
            print(entry.id, entry.latest_version)

See rubisco.ruxr.client for the repository configuration and
rubisco.ruxr.pool for the data model.
"""

from rubisco.ruxr.client import (
    RUXRRepository,
    get_repositories,
    repository_names,
)
from rubisco.ruxr.pool import (
    Dependence,
    PackageMetadata,
    PackageVersion,
    ReleaseEntry,
    ReleaseIndex,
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
