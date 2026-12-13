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

"""Client of the RUXR extension repository.

A repository is a static file pool served over HTTP, so the client
only needs to fetch a handful of JSON files and one package archive::

    <repository>/pool/Release.json        -> ReleaseIndex
    <repository>/pool/<id>/rubisco.json   -> PackageMetadata
    <repository>/pool/<id>/<file>.rubp    -> the RuBP package

Which repositories are used is controlled by the 'repositories' key of
the Rubisco config file. It accepts a URL, a list of URLs or a mapping
of names to URLs::

    {
        "repositories": {
            "official": "https://cppp-project.github.io/ruxr"
        }
    }

Without any configuration the official repository is used.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast
from urllib.parse import urlparse

import requests
from beartype import beartype

from rubisco.config import (
    RUXR_DEFAULT_REPOSITORY,
    RUXR_DEFAULT_REPOSITORY_NAME,
    RUXR_PACKAGE_METADATA_FILE_PATH,
    RUXR_POOL_RELEASE_FILE_PATH,
    RUXR_REPOSITORIES_CONFIG_KEY,
    RUXR_REPOSITORY_AUTO,
    TIMEOUT,
)
from rubisco.kernel.config_file import config_file
from rubisco.kernel.ext_name_check import is_valid_extension_name
from rubisco.lib.exceptions import RUXRError
from rubisco.lib.l10n import _
from rubisco.lib.log import logger
from rubisco.lib.variable.fast_format_str import fast_format_str
from rubisco.lib.wget import wget
from rubisco.ruxr.pool import PackageMetadata, ReleaseEntry, ReleaseIndex

__all__ = [
    "RUXRRepository",
    "get_repositories",
    "repository_names",
]


def _name_of(url: str) -> str:
    """Derive a repository name from its URL.

    Args:
        url (str): The repository URL.

    Returns:
        str: The derived name.

    """
    if url.rstrip("/") == RUXR_DEFAULT_REPOSITORY:
        return RUXR_DEFAULT_REPOSITORY_NAME
    parsed = urlparse(url)
    # 'hostname' drops the port, so 'http://host:1' and 'http://host:2'
    # get the same name (and _merge_names() makes it unique).
    netloc = (parsed.hostname or parsed.netloc).removeprefix("www.")
    return netloc or RUXR_DEFAULT_REPOSITORY_NAME


class RUXRRepository:
    """A client of one RUXR extension repository.

    Attributes:
        name (str): The repository name. It is used by the
            '--repository' option to select the repository.
        url (str): The base URL of the repository, without a trailing
            slash.

    """

    def __init__(
        self,
        url: str,
        name: str = RUXR_DEFAULT_REPOSITORY_NAME,
    ) -> None:
        """Initialize a repository client.

        Args:
            url (str): The base URL of the repository.
            name (str, optional): The repository name. Defaults to the
                official repository name.

        """
        self.name = name
        self.url = url.rstrip("/")
        self._index: ReleaseIndex | None = None

    def __repr__(self) -> str:
        """Return a debug representation.

        Returns:
            str: The representation.

        """
        return f"{type(self).__name__}(name={self.name!r}, url={self.url!r})"

    def __str__(self) -> str:
        """Return a printable representation.

        Returns:
            str: The representation.

        """
        return fast_format_str(
            "${{name}} ([blue][underline]${{url}}[/underline][/blue])",
            fmt={"name": self.name, "url": self.url},
        )

    @beartype
    def _get_json(self, path: str) -> dict[str, Any]:
        """Fetch a JSON object from the repository.

        Args:
            path (str): The path relative to the repository root.

        Returns:
            dict[str, Any]: The decoded JSON object.

        Raises:
            RUXRError: If the file cannot be fetched or is not a JSON
                object.

        """
        url = f"{self.url}{path}"
        logger.debug("Fetching repository file: %s", url)
        try:
            response = requests.get(url, timeout=TIMEOUT)
            response.raise_for_status()
        except requests.RequestException as exc:
            raise RUXRError(
                fast_format_str(
                    _("Failed to fetch '${{url}}': ${{error}}."),
                    fmt={"url": url, "error": str(exc)},
                ),
                hint=fast_format_str(
                    _(
                        "Check your network connection, or check the"
                        " 'repositories' key of the Rubisco config file."
                        " Current repository: ${{url}}.",
                    ),
                    fmt={"url": self.url},
                ),
            ) from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise RUXRError(
                fast_format_str(
                    _("'${{url}}' is not a valid JSON document."),
                    fmt={"url": url},
                ),
            ) from exc
        if not isinstance(data, dict):
            msg = fast_format_str(
                _("'${{url}}' must contain a JSON object."),
                fmt={"url": url},
            )
            raise RUXRError(msg)
        return cast("dict[str, Any]", data)

    @beartype
    def get_index(self, *, refresh: bool = False) -> ReleaseIndex:
        """Fetch the package index of the repository.

        The result is cached, so following calls will not hit the
        network again.

        Args:
            refresh (bool, optional): Drop the cache and fetch again.
                Defaults to False.

        Returns:
            ReleaseIndex: The package index.

        """
        if self._index is None or refresh:
            source = f"{self.url}{RUXR_POOL_RELEASE_FILE_PATH}"
            self._index = ReleaseIndex.from_dict(
                self._get_json(RUXR_POOL_RELEASE_FILE_PATH),
                source,
            )
        return self._index

    @beartype
    def find(self, patterns: list[str]) -> list[ReleaseEntry]:
        """Search packages in the repository.

        Args:
            patterns (list[str]): The regular expression patterns.
                See ReleaseIndex.search() for the matching rules.

        Returns:
            list[ReleaseEntry]: The matched packages.

        Raises:
            RUXRError: If a pattern is not a valid regular expression.

        """
        return self.get_index().search(patterns)

    @beartype
    def contains(self, package_id: str) -> bool:
        """Check whether the repository contains a package.

        Args:
            package_id (str): The package id.

        Returns:
            bool: True if the package exists.

        Raises:
            RUXRError: If the index cannot be fetched.

        """
        return package_id in self.get_index()

    @beartype
    def get_metadata(self, package_id: str) -> PackageMetadata:
        """Fetch the full metadata of a package.

        Args:
            package_id (str): The package id.

        Returns:
            PackageMetadata: The package metadata.

        Raises:
            RUXRError: If the package does not exist or the metadata
                cannot be fetched or parsed.

        """
        _check_package_id(package_id)
        # Report a friendly error before requesting the metadata file,
        # and resolve the canonical id (the lookup is case-insensitive).
        canonical_id = self.get_index().get(package_id).id
        path = fast_format_str(
            RUXR_PACKAGE_METADATA_FILE_PATH,
            fmt={"package": canonical_id},
        )
        source = f"{self.url}{path}"
        return PackageMetadata.from_dict(
            self._get_json(path),
            canonical_id,
            source,
        )

    @beartype
    def get_download_url(self, package_id: str) -> str:
        """Get the URL used to download a package.

        Args:
            package_id (str): The package id.

        Returns:
            str: The download URL.

        Raises:
            RUXRError: If the package does not exist or the repository
                does not provide a download URL.

        """
        url = self.get_metadata(package_id).download_url
        if not url:
            msg_ = _(
                "The repository does not provide a download URL for '${{id}}'.",
            )
            msg = fast_format_str(
                msg_,
                fmt={"id": package_id},
            )
            raise RUXRError(
                msg,
                hint=_(
                    "Ask the repository maintainer to publish a release"
                    " of this package.",
                ),
            )
        return url

    @beartype
    def download(self, package_id: str, dest_dir: Path) -> Path:
        """Download a package archive to a directory.

        Args:
            package_id (str): The package id.
            dest_dir (Path): The directory to save the package file.

        Returns:
            Path: The path of the downloaded package file.

        Raises:
            RUXRError: If the package does not exist or the repository
                does not provide a download URL.

        """
        url = self.get_download_url(package_id)
        suffix = Path(urlparse(url).path).suffix or ".rubp"
        save_to = dest_dir / f"{package_id}{suffix}"
        logger.info(
            "Downloading package '%s' from '%s' ...",
            package_id,
            url,
        )
        try:
            wget(url, save_to)
        except requests.RequestException as exc:
            raise RUXRError(
                fast_format_str(
                    _("Failed to download '${{url}}': ${{error}}."),
                    fmt={"url": url, "error": str(exc)},
                ),
                hint=fast_format_str(
                    _(
                        "The repository may publish a broken download"
                        " URL: ${{url}}.",
                    ),
                    fmt={"url": self.url},
                ),
            ) from exc
        return save_to


def _check_package_id(package_id: str) -> None:
    """Check that a package id is safe to put into an URL.

    Args:
        package_id (str): The package id.

    Raises:
        RUXRError: If the package id is invalid.

    """
    if not is_valid_extension_name(package_id):
        msg = fast_format_str(
            _("Invalid package id: '${{id}}'."),
            fmt={"id": package_id},
        )
        hint = _(
            "A package id can only contain letters, digits, '_', '.' and '-'.",
        )
        raise RUXRError(
            msg,
            hint=hint,
        )


def _default_repositories() -> dict[str, str]:
    """Return the built-in repository configuration.

    Returns:
        dict[str, str]: The mapping of repository names to URLs.

    """
    return {RUXR_DEFAULT_REPOSITORY_NAME: RUXR_DEFAULT_REPOSITORY}


def _merge_names(repositories: dict[str, str], url: str) -> None:
    """Add a URL to a repository mapping, keeping names unique.

    Args:
        repositories (dict[str, str]): The mapping to update.
        url (str): The repository URL to add.

    """
    name = _name_of(url)
    if name in repositories:
        if repositories[name] == url:
            return
        index = 2
        while f"{name}{index}" in repositories:
            index += 1
        name = f"{name}{index}"
    repositories[name] = url


def _bad_repositories_type(raw: object) -> RUXRError:
    """Build the error for an unsupported 'repositories' value.

    Args:
        raw (object): The configured value.

    Returns:
        RUXRError: The error to raise.

    """
    msg = fast_format_str(
        _(
            "The '${{key}}' configuration must be a URL, a list of"
            " URLs, or a mapping of names to URLs.",
        ),
        fmt={"key": RUXR_REPOSITORIES_CONFIG_KEY},
    )
    return RUXRError(
        msg,
        hint=fast_format_str(
            _("See the value: ${{value}}."),
            fmt={"value": repr(raw)},
        ),
    )


def _parse_url_list(
    raw: str | list[object] | tuple[object, ...],
) -> dict[str, str]:
    """Parse a URL or a list of URLs into a repository mapping.

    Args:
        raw (str | list[object] | tuple[object, ...]): The configured
            value.

    Returns:
        dict[str, str]: The mapping of repository names to URLs.

    Raises:
        RUXRError: If the list contains anything but URLs.

    """
    repositories: dict[str, str] = {}
    items = [raw] if isinstance(raw, str) else raw
    for item in items:
        if not isinstance(item, str):
            raise _bad_repositories_type(raw)
        if item:
            _merge_names(repositories, item)
    return repositories


def _parse_url_mapping(raw: dict[object, object]) -> dict[str, str]:
    """Parse a mapping of names to URLs into a repository mapping.

    Args:
        raw (dict[object, object]): The configured value.

    Returns:
        dict[str, str]: The mapping of repository names to URLs.

    Raises:
        RUXRError: If the mapping contains anything but URLs.

    """
    repositories: dict[str, str] = {}
    for name, url in raw.items():
        if not isinstance(name, str) or not isinstance(url, str):
            raise _bad_repositories_type(raw)
        if url:
            repositories[name] = url
    return repositories


def _load_repositories() -> dict[str, str]:
    """Load the repository configuration of the config file.

    Returns:
        dict[str, str]: The mapping of repository names to URLs. It
            falls back to the official repository if nothing is
            configured.

    Raises:
        RUXRError: If the 'repositories' key has an unsupported type.

    """
    raw = config_file.config.get(RUXR_REPOSITORIES_CONFIG_KEY)
    if raw is None:
        return _default_repositories()

    if isinstance(raw, str | list | tuple):
        repositories = _parse_url_list(
            cast("str | list[object] | tuple[object, ...]", raw),
        )
    elif isinstance(raw, dict):
        repositories = _parse_url_mapping(cast("dict[object, object]", raw))
    else:
        raise _bad_repositories_type(raw)

    return repositories or _default_repositories()


def repository_names() -> list[str]:
    """List the names of the configured repositories.

    Returns:
        list[str]: The repository names, in configuration order.

    """
    return list(_load_repositories())


def get_repositories(
    select: str = RUXR_REPOSITORY_AUTO,
) -> list[RUXRRepository]:
    """Build repository clients according to the configuration.

    Args:
        select (str, optional): The repository name or URL to use. It
            defaults to 'auto', which means "all configured
            repositories, in configuration order". Defaults to
            RUXR_REPOSITORY_AUTO.

    Returns:
        list[RUXRRepository]: One or more repository clients.

    Raises:
        RUXRError: If the selected repository is not configured.

    """
    repositories = _load_repositories()
    if not select or select == RUXR_REPOSITORY_AUTO:
        return [RUXRRepository(url, name) for name, url in repositories.items()]

    for name, url in repositories.items():
        if select in {name, url, url.rstrip("/")}:
            return [RUXRRepository(url, name)]

    msg = fast_format_str(
        _("Repository '${{repo}}' is not configured."),
        fmt={"repo": select},
    )
    raise RUXRError(
        msg,
        hint=fast_format_str(
            _(
                "Configured repositories: ${{names}}. Add it to the"
                " '${{key}}' key of the Rubisco config file.",
            ),
            fmt={
                "names": ", ".join(repositories),
                "key": RUXR_REPOSITORIES_CONFIG_KEY,
            },
        ),
    )
