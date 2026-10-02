# -*- mode: python -*-
# vi: set ft=python :

# Copyright (C) 2025 The C++ Plus Project.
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

"""C++ Plus Rubisco extension repository command lines.

These commands implement the client side of the RUXR extension
repository. See also 'rubisco ext install', which accepts package ids
besides package files.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from rubisco.cli.output import show_exception
from rubisco.config import RUXR_REPOSITORY_AUTO
from rubisco.envutils.packages import install_extension
from rubisco.kernel.command_event.args import (
    Argument,
    DynamicArguments,
    Option,
    load_callback_args,
)
from rubisco.kernel.command_event.callback import EventCallback
from rubisco.kernel.command_event.event_file_data import EventFileData
from rubisco.kernel.command_event.event_path import EventPath
from rubisco.lib.convert import convert_to
from rubisco.lib.exceptions import RUXRError
from rubisco.lib.fileutil import TemporaryObject
from rubisco.lib.l10n import _
from rubisco.lib.variable.fast_format_str import fast_format_str
from rubisco.ruxr import RUXRRepository, get_repositories
from rubisco.shared.ktrigger import IKernelTrigger, call_ktrigger

if TYPE_CHECKING:
    from collections.abc import Sequence

    from rubisco.envutils.env import RUEnvironment
    from rubisco.lib.version import Version
    from rubisco.ruxr.pool import PackageMetadata, ReleaseEntry

__all__ = [
    "install_from_repositories",
    "register_ruxr_cmds",
    "search_packages",
    "show_remote_packages",
]


def _output(message: str) -> None:
    """Print a message through the kernel trigger.

    Args:
        message (str): The rich formatted message.

    """
    call_ktrigger(IKernelTrigger.on_output, message=message)


def _repository_option() -> Option[str]:
    """Build the '--repository' option shared by repository commands.

    Returns:
        Option[str]: The option.

    """
    return Option[str](
        name="repository",
        aliases=["R"],
        title=_("Repository to use."),
        description=_(
            "Repository name or URL. Use 'auto' to use all the"
            " configured repositories.",
        ),
        typecheck=str,
        default=RUXR_REPOSITORY_AUTO,
        ext_attributes={
            "cli-advanced-options": [
                {
                    "name": "-a",
                    "help": _("Use all the configured repositories."),
                    "action": "store_const",
                    "const": RUXR_REPOSITORY_AUTO,
                },
            ],
        },
    )


def _entry_title(entry: ReleaseEntry, repo: RUXRRepository) -> str:
    """Build the first line of a package list item.

    Args:
        entry (ReleaseEntry): The package entry.
        repo (RUXRRepository): The repository holding the entry.

    Returns:
        str: The rich formatted title.

    """
    # The id is what the user types, so it comes first.
    title = f"[magenta]{entry.id}[/magenta]"
    if entry.name.casefold() != entry.id.casefold():
        title += f" [green]{entry.name}[/green]"
    return (
        f"{title}/[bold]{repo.name}[/bold]"
        f" [cyan]{entry.latest_version}[/cyan]\n\t{entry.description}"
    )


def _search_all(
    repos: Sequence[RUXRRepository],
    patterns: list[str],
) -> list[tuple[RUXRRepository, ReleaseEntry]]:
    """Search packages in several repositories.

    An unreachable repository is reported as a warning and skipped, so
    one broken repository does not break the whole search.

    Args:
        repos (Sequence[RUXRRepository]): The repositories to search.
        patterns (list[str]): The regular expression patterns.

    Returns:
        list[tuple[RUXRRepository, ReleaseEntry]]: The matched
            packages, with the repository holding them.

    """
    result: list[tuple[RUXRRepository, ReleaseEntry]] = []
    for repo in repos:
        try:
            result.extend((repo, entry) for entry in repo.find(patterns))
        except RUXRError as exc:
            show_exception(exc, as_warn=True)
    return result


def search_packages(
    options: list[Option[Any]],
    args: list[Argument[Any]],
) -> None:
    """For 'rubisco ext search PATTERNS' command.

    Args:
        options (list[Option[Any]]): List of options.
        args (list[Argument[Any]]): List of arguments.

    """
    opts, args_ = load_callback_args(options, args)
    patterns: list[str] = args_
    repository: str = convert_to(opts["repository"], str)

    found = _search_all(get_repositories(repository), patterns)
    if not found:
        call_ktrigger(IKernelTrigger.on_hint, message=_("No packages found."))
        return
    for repo, entry in found:
        _output(_entry_title(entry, repo))


def _format_deps(metadata: PackageMetadata) -> str:
    """Format the dependencies of a package.

    Args:
        metadata (PackageMetadata): The package metadata.

    Returns:
        str: The rich formatted dependency list.

    """
    deps: list[str] = []
    for dep in metadata.deps:
        text = f"{dep.name} {dep.version}".strip()
        if dep.section:
            text = f"{text} ([bold]{dep.section}[/bold])"
        deps.append(text)
    return ", ".join(deps) if deps else _("None")


def _show_remote_package(
    entry: ReleaseEntry,
    metadata: PackageMetadata,
    repo: RUXRRepository,
) -> None:
    """Print the metadata of a remote package.

    Args:
        entry (ReleaseEntry): The package entry of the index.
        metadata (PackageMetadata): The full package metadata.
        repo (RUXRRepository): The repository holding the package.

    """
    _output(
        fast_format_str(
            _("Package: [green]${{name}}[/green] ([magenta]${{id}}[/magenta])"),
            fmt={"name": metadata.name or entry.name, "id": entry.id},
        ),
    )

    versions = ", ".join(
        f"[cyan]{item.version}[/cyan]"
        + (f" ({item.date})" if item.date else "")
        for item in metadata.versions
    )
    if not versions:
        versions = f"[cyan]{entry.latest_version}[/cyan]"
    _output(
        fast_format_str(
            _("Versions: ${{versions}}"),
            fmt={"versions": versions},
        ),
    )
    _output(
        fast_format_str(
            _("Repository: [bold]${{repo}}[/bold]"),
            fmt={"repo": repo.name},
        ),
    )
    _output(
        fast_format_str(
            _("Maintainers: ${{maintainers}}"),
            fmt={
                "maintainers": ", ".join(
                    str(maintainer) for maintainer in metadata.maintainers
                )
                or entry.first_maintainer,
            },
        ),
    )
    _output(
        fast_format_str(
            _("Homepage: ${{homepage}}"),
            fmt={"homepage": metadata.homepage or "-"},
        ),
    )
    _output(
        fast_format_str(
            _("License: ${{license}}"),
            fmt={"license": metadata.pkg_license or "-"},
        ),
    )
    _output(
        fast_format_str(
            _("Tags: ${{tags}}"),
            fmt={"tags": ", ".join(metadata.tags) or "-"},
        ),
    )
    _output(
        fast_format_str(
            _("Dependencies: ${{deps}}"),
            fmt={"deps": _format_deps(metadata)},
        ),
    )
    _output(
        fast_format_str(
            _("Description: ${{desc}}"),
            fmt={"desc": metadata.description or entry.description},
        ),
    )
    _output(
        fast_format_str(
            _(
                "Install it with: [bold]rubisco ext install ${{id}}[/bold]",
            ),
            fmt={"id": entry.id},
        ),
    )


def show_remote_packages(
    options: list[Option[Any]],
    args: list[Argument[Any]],
) -> None:
    """For 'rubisco ext info PACKAGES' command.

    Args:
        options (list[Option[Any]]): List of options.
        args (list[Argument[Any]]): List of arguments.

    """
    opts, args_ = load_callback_args(options, args)
    package_ids: list[str] = args_
    repository: str = convert_to(opts["repository"], str)

    repos = get_repositories(repository)
    for index, package_id in enumerate(package_ids):
        repo, entry = _locate_package(repos, package_id)
        try:
            metadata = repo.get_metadata(package_id)
        except RUXRError as exc:
            show_exception(exc, as_warn=True)
            continue
        _show_remote_package(entry, metadata, repo)
        if index != len(package_ids) - 1:
            _output("")


def _locate_package(
    repos: Sequence[RUXRRepository],
    package_id: str,
) -> tuple[RUXRRepository, ReleaseEntry]:
    """Find a package in the given repositories.

    Args:
        repos (Sequence[RUXRRepository]): The repositories to look in.
        package_id (str): The package id.

    Returns:
        tuple[RUXRRepository, ReleaseEntry]: The repository holding the
            package, and the package entry.

    Raises:
        RUXRError: If no repository holds the package.

    """
    for repo in repos:
        try:
            entry = repo.get_index().get(package_id)
        except RUXRError as exc:
            show_exception(exc, as_warn=True)
            continue
        return repo, entry

    msg = fast_format_str(
        _("Package '${{id}}' was not found in any repository."),
        fmt={"id": package_id},
    )
    raise RUXRError(
        msg,
        hint=fast_format_str(
            _("Searched repositories: ${{names}}."),
            fmt={"names": ", ".join(repo.name for repo in repos)},
        ),
    )


def _installed_version(
    dest: RUEnvironment,
    package_id: str,
) -> Version | None:
    """Get the installed version of a package.

    Args:
        dest (RUEnvironment): The destination environment.
        package_id (str): The package id.

    Returns:
        Version | None: The installed version, or None if the package
            is not installed.

    """
    if not dest.exists():
        return None
    installed = dest.db_handle.query_packages([re.escape(package_id)])
    versions = [pkg.version for pkg in installed]
    return max(versions, default=None)


def install_from_repositories(
    package_ids: Sequence[str],
    dest: RUEnvironment,
    repository: str = RUXR_REPOSITORY_AUTO,
) -> None:
    """Download packages from the repositories and install them.

    Args:
        package_ids (Sequence[str]): The package ids to install.
        dest (RUEnvironment): The destination environment.
        repository (str, optional): The repository name or URL. Use
            'auto' to search all the configured repositories. Defaults
            to RUXR_REPOSITORY_AUTO.

    Raises:
        RUXRError: If a package was not found in any repository, or the
            repository does not provide a download URL.

    """
    repos = get_repositories(repository)
    for package_id in package_ids:
        repo, entry = _locate_package(repos, package_id)

        installed = _installed_version(dest, package_id)
        if installed is not None and installed >= entry.latest_version:
            call_ktrigger(
                IKernelTrigger.on_hint,
                message=fast_format_str(
                    _(
                        "The latest version of '${{name}}' is already"
                        " installed.",
                    ),
                    fmt={"name": package_id},
                ),
            )
            continue

        with TemporaryObject.new_directory() as temp_dir:
            pkg_file = repo.download(package_id, temp_dir.path)
            install_extension(pkg_file, dest)


def register_ruxr_cmds() -> None:
    """Register extension repository commands."""
    # Command "ext search".
    EventPath("/ext/search").mkfile(
        EventFileData(
            args=DynamicArguments(
                name="patterns",
                title=_("Packages matching patterns."),
                description=_(
                    "Regular expression patterns matched against the"
                    " package id, name, description, maintainer and tags.",
                ),
                mincount=0,
            ),
            callbacks=[
                EventCallback(
                    callback=search_packages,
                    description=_(
                        "Default callback for search Rubisco extensions.",
                    ),
                ),
            ],
        ),
        description=_("Search extensions in the repositories."),
        options=[_repository_option()],
    )

    # Command "ext info".
    EventPath("/ext/info").mkfile(
        EventFileData(
            args=DynamicArguments(
                name="packages",
                title=_("Package ids."),
                description=_("Package ids to show."),
                mincount=1,
            ),
            callbacks=[
                EventCallback(
                    callback=show_remote_packages,
                    description=_(
                        "Default callback for show remote Rubisco extensions.",
                    ),
                ),
            ],
        ),
        description=_("Show remote extensions info with package ids."),
        options=[_repository_option()],
    )
