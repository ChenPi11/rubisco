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

"""Data model of the RUXR extension repository pool.

A RUXR repository is a static file pool. Its layout is::

    <repository>/pool/Release.json        # The package index.
    <repository>/pool/<id>/rubisco.json   # The package metadata.
    <repository>/pool/<id>/README.md      # The package readme.
    <repository>/pool/<id>/LICENSE        # The package license.

``Release.json`` holds a ``pool`` mapping of package ids to short
entries (used to render a package list), while
``pool/<id>/rubisco.json`` holds the full metadata of one package.

The Python attribute names use underscores, so a ``convert_key``
function translates them back to the dashed keys used by the
repository (e.g. ``latest_version`` -> ``latest-version``), plus a
special case for ``pkg_license`` -> ``license`` because ``license``
shadows a Python builtin.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, cast

from beartype import beartype
from dacite import Config, from_dict
from dacite.exceptions import DaciteError

from rubisco.config import RUXR_POOL_KEY
from rubisco.kernel.project_config.maintainer import Maintainer
from rubisco.lib.exceptions import RUXRError
from rubisco.lib.l10n import _
from rubisco.lib.typecheck import get_dict_check
from rubisco.lib.variable.fast_format_str import fast_format_str
from rubisco.lib.version import Version

__all__ = [
    "Dependence",
    "PackageMetadata",
    "PackageVersion",
    "ReleaseEntry",
    "ReleaseIndex",
]


def _convert_key(key: str) -> str:
    """Convert a dataclass field name to a repository data key.

    Args:
        key (str): The dataclass field name.

    Returns:
        str: The key used by the repository files.

    """
    if key == "pkg_license":
        return "license"
    return key.replace("_", "-")


_DACITE_CONFIG = Config(
    cast=[Version],
    type_hooks={Maintainer: Maintainer.parse},
    convert_key=_convert_key,
)


def _parse_error(source: str, reason: str) -> RUXRError:
    """Build a parse error with the data source attached.

    Args:
        source (str): Where the data comes from. e.g. an URL.
        reason (str): Why the data cannot be parsed.

    Returns:
        RUXRError: The error to raise.

    """
    return RUXRError(
        fast_format_str(
            _("Failed to parse repository data of '${{source}}': ${{reason}}."),
            fmt={"source": source, "reason": reason},
        ),
        hint=_(
            "The repository may be broken or incompatible with this"
            " version of Rubisco.",
        ),
    )


# dacite raises DaciteError, but the type hooks (Version and
# Maintainer) may raise these too when the value has a wrong type.
_PARSE_ERRORS = (DaciteError, KeyError, TypeError, ValueError)


@dataclass
class Dependence:
    """A dependency declared by a package.

    The ``section`` tells where the dependency comes from. Known
    sections are 'pypi', 'xmake' and 'cpp'.
    """

    name: str = ""
    version: str = ""
    url: str = ""
    section: str | None = None
    marker: str = ""


@dataclass
class PackageVersion:
    """A published version of a package.

    Attributes:
        version: The version number.
        url: The download URL. It may be empty.
        date: The release date. It may be empty.

    """

    version: Version = field(default_factory=lambda: Version("0.0.0"))
    url: str = ""
    date: str = ""


@dataclass
class ReleaseEntry:
    """A short package entry of the package index.

    It is one value of the ``pool`` mapping in ``Release.json``.
    """

    id: str = ""
    name: str = ""
    description: str = ""
    latest_version: Version = field(default_factory=lambda: Version("0.0.0"))
    first_maintainer: str = ""
    icon: str | None = None
    tags: list[str] = field(default_factory=list[str])

    @classmethod
    @beartype
    def from_dict(
        cls,
        data: dict[str, Any],
        source: str = "",
    ) -> ReleaseEntry:
        """Create a ReleaseEntry instance from a dict.

        Args:
            data (dict[str, Any]): The raw repository data.
            source (str, optional): Where the data comes from. It is
                only used to build error messages. Defaults to "".

        Returns:
            ReleaseEntry: The parsed entry.

        Raises:
            RUXRError: If the data is malformed.

        """
        try:
            return from_dict(cls, data, config=_DACITE_CONFIG)
        except _PARSE_ERRORS as exc:
            raise _parse_error(source, str(exc)) from exc


@dataclass
class PackageMetadata:  # pylint: disable=too-many-instance-attributes
    """The full metadata of one package.

    It is the content of ``pool/<id>/rubisco.json``.
    """

    id: str = ""
    name: str = ""
    description: str = ""
    icon: str | None = None
    maintainers: list[Maintainer] = field(default_factory=list[Maintainer])
    versions: list[PackageVersion] = field(
        default_factory=list[PackageVersion],
    )
    pkg_license: str = ""
    homepage: str = ""
    tags: list[str] = field(default_factory=list[str])
    deps: list[Dependence] = field(default_factory=list[Dependence])
    latest_release: str = ""

    @classmethod
    @beartype
    def from_dict(
        cls,
        data: dict[str, Any],
        package_id: str = "",
        source: str = "",
    ) -> PackageMetadata:
        """Create a PackageMetadata instance from a dict.

        Args:
            data (dict[str, Any]): The raw repository data.
            package_id (str, optional): The package id. The repository
                file does not contain it, so it must be passed in.
                Defaults to "".
            source (str, optional): Where the data comes from. It is
                only used to build error messages. Defaults to "".

        Returns:
            PackageMetadata: The parsed metadata.

        Raises:
            RUXRError: If the data is malformed.

        """
        try:
            metadata = from_dict(cls, data, config=_DACITE_CONFIG)
        except _PARSE_ERRORS as exc:
            raise _parse_error(source, str(exc)) from exc
        if package_id:
            metadata.id = package_id
        return metadata

    @property
    def latest_version(self) -> PackageVersion | None:
        """Return the latest published version.

        The repository stores the newest version first.

        Returns:
            PackageVersion | None: The latest version, or None if the
                package does not publish any version.

        """
        return self.versions[0] if self.versions else None

    @property
    def download_url(self) -> str:
        """Return the URL used to download the package.

        The ``versions[].url`` of the latest version wins. The
        ``latest-release`` URL is used as a fallback.

        Returns:
            str: The download URL. It may be empty if the repository
                does not provide one.

        """
        latest = self.latest_version
        if latest is not None and latest.url:
            return latest.url
        return self.latest_release


@dataclass
class ReleaseIndex:
    """The package index of a repository.

    It is the content of ``Release.json``.
    """

    pool: dict[str, ReleaseEntry] = field(
        default_factory=dict[str, ReleaseEntry],
    )

    @classmethod
    @beartype
    def from_dict(
        cls,
        data: dict[str, Any],
        source: str = "",
    ) -> ReleaseIndex:
        """Create a ReleaseIndex instance from a dict.

        Args:
            data (dict[str, Any]): The raw repository data.
            source (str, optional): Where the data comes from. It is
                only used to build error messages. Defaults to "".

        Returns:
            ReleaseIndex: The parsed index.

        Raises:
            RUXRError: If the data is malformed.

        """
        try:
            pool = cast(
                "dict[str, dict[str, object]]",
                get_dict_check(
                    data,
                    RUXR_POOL_KEY,
                    valtype=dict[str, dict[str, object]],
                ),
            )
        except _PARSE_ERRORS as exc:
            raise _parse_error(source, str(exc)) from exc

        entries: dict[str, ReleaseEntry] = {}
        for package_id, item in pool.items():
            entries[str(package_id)] = ReleaseEntry.from_dict(
                {**item, "id": str(package_id)},
                source,
            )
        return cls(pool=entries)

    @beartype
    def get(self, package_id: str) -> ReleaseEntry:
        """Get a package entry by its id.

        The lookup is case-insensitive if there is no exact match.

        Args:
            package_id (str): The package id.

        Returns:
            ReleaseEntry: The package entry.

        Raises:
            RUXRError: If the package does not exist.

        """
        entry = self.pool.get(package_id)
        if entry is not None:
            return entry
        lowered = package_id.casefold()
        for candidate in self.pool.values():
            if candidate.id.casefold() == lowered:
                return candidate
        msg = fast_format_str(
            _("Package '${{id}}' does not exist in the repository."),
            fmt={"id": package_id},
        )
        raise RUXRError(
            msg,
            hint=_("Run 'rubisco ext search' to list available packages."),
        )

    @beartype
    def search(self, patterns: list[str]) -> list[ReleaseEntry]:
        """Search packages with regular expression patterns.

        A package matches if any pattern matches its id, name,
        description, first maintainer or one of its tags. All patterns
        are treated as a single query, so a package matched by any of
        them is returned. An empty pattern list matches everything.

        Args:
            patterns (list[str]): The regular expression patterns.

        Returns:
            list[ReleaseEntry]: The matched packages.

        Raises:
            RUXRError: If a pattern is not a valid regular expression.

        """
        if not patterns:
            return list(self.pool.values())

        regexes: list[re.Pattern[str]] = []
        for pattern in patterns:
            try:
                regexes.append(re.compile(pattern))
            except re.error as exc:
                msg_ = _(
                    "Invalid regular expression '${{pattern}}': ${{error}}.",
                )
                msg = fast_format_str(
                    msg_,
                    fmt={"pattern": pattern, "error": str(exc)},
                )
                raise RUXRError(
                    msg,
                    hint=_("Escape the pattern if you meant a literal text."),
                ) from exc

        result: list[ReleaseEntry] = []
        for entry in self.pool.values():
            fields = (
                entry.id,
                entry.name,
                entry.description,
                entry.first_maintainer,
                *entry.tags,
            )
            if any(rx.search(text) for rx in regexes for text in fields):
                result.append(entry)
        return result

    def __len__(self) -> int:
        """Return the number of packages in the index.

        Returns:
            int: The number of packages.

        """
        return len(self.pool)

    def __contains__(self, package_id: object) -> bool:
        """Check whether a package id exists in the index.

        Args:
            package_id (object): The package id to check.

        Returns:
            bool: True if the package exists.

        """
        return isinstance(package_id, str) and package_id in self.pool
