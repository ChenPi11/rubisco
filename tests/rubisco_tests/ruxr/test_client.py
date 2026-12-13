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

"""Test for the RUXR repository client."""

import json
import threading
import zipfile
from collections.abc import Iterator
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import cast

import pytest

from rubisco.config import RUXR_DEFAULT_REPOSITORY, RUXR_REPOSITORIES_CONFIG_KEY
from rubisco.kernel.config_file import config_file
from rubisco.lib.exceptions import RUXRError
from rubisco.ruxr.client import (
    RUXRRepository,
    get_repositories,
    repository_names,
)

POOL_DATA: dict[str, object] = {
    "pool": {
        "demo": {
            "name": "Demo Extension",
            "description": "A demo extension.",
            "latest-version": "0.1.0",
            "first-maintainer": "Tester",
            "icon": None,
            "tags": ["rubisco", "demo"],
        },
    },
}

METADATA_DATA: dict[str, object] = {
    "name": "Demo Extension",
    "description": "A demo extension.",
    "icon": None,
    "maintainers": [{"name": "Tester"}],
    "versions": [
        {
            "version": "0.1.0",
            "date": "2026-01-01",
            "url": "@URL@/pool/demo/demo.rubp",
        },
    ],
    "license": "GPL-3.0",
    "homepage": "https://example.com/demo",
    "tags": ["rubisco", "demo"],
    "deps": [],
    "latest-release": "@URL@/pool/demo/demo.rubp",
}


class _QuietHandler(SimpleHTTPRequestHandler):
    """A request handler that does not log to stderr."""

    def log_message(self, *_args: object, **_kwargs: object) -> None:
        """Drop the log message."""


def _write_json(path: Path, data: dict[str, object]) -> None:
    """Write a JSON file.

    Args:
        path (Path): The file to write.
        data (dict[str, object]): The data to write.

    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def _build_pool(root: Path) -> None:
    """Build a fake repository pool.

    Args:
        root (Path): The directory served as the repository root.

    """
    _write_json(root / "pool" / "Release.json", POOL_DATA)
    package_dir = root / "pool" / "demo"
    _write_json(package_dir / "rubisco.json", METADATA_DATA)
    # The download url is only known once the server is listening, so
    # the placeholder is replaced by the fixture.
    with zipfile.ZipFile(package_dir / "demo.rubp", "w") as pkg_file:
        pkg_file.writestr("rubisco.json", "{}")
        pkg_file.writestr("demo/__init__.py", "")


@pytest.fixture
def repository_shim(tmp_path: Path) -> Iterator[tuple[RUXRRepository, Path]]:
    """Serve a fake repository and return a client of it.

    Args:
        tmp_path (Path): The pytest temporary directory.

    Yields:
        tuple[RUXRRepository, Path]: The client and the pool directory.

    """
    _build_pool(tmp_path)
    handler = partial(_QuietHandler, directory=str(tmp_path))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"
    # Resolve the download url placeholders now that the port is known.
    metadata_file = tmp_path / "pool" / "demo" / "rubisco.json"
    metadata = json.loads(metadata_file.read_text(encoding="utf-8"))
    metadata_file.write_text(
        json.dumps(_replace_url(metadata, base_url)),
        encoding="utf-8",
    )
    try:
        yield RUXRRepository(base_url, "local"), tmp_path
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _replace_url(data: object, base_url: str) -> object:
    """Replace the '@URL@' placeholder in the repository data.

    Args:
        data (object): The repository data.
        base_url (str): The repository base URL.

    Returns:
        object: The data with resolved URLs.

    """
    if isinstance(data, dict):
        return {
            key: _replace_url(value, base_url)
            for key, value in cast("dict[str, object]", data).items()
        }
    if isinstance(data, list):
        return [
            _replace_url(item, base_url)
            for item in cast(
                "list[object]",
                data,
            )
        ]
    if isinstance(data, str):
        return data.replace("@URL@", base_url)
    return data


class TestRepository:
    """Test for the RUXR repository client."""

    def test_get_index(
        self,
        repository_shim: tuple[RUXRRepository, Path],
    ) -> None:
        """Test fetching the package index."""
        repo, _path = repository_shim
        index = repo.get_index()
        if "demo" not in index:
            pytest.fail(f"Expect the 'demo' package, got {index.pool!r}")
        entry = index.get("demo")
        if entry.name != "Demo Extension":
            pytest.fail(f"Expect 'Demo Extension', got {entry.name}")
        # The index is cached.
        if repo.get_index() is not index:
            pytest.fail("Expect the index to be cached.")

    def test_find(self, repository_shim: tuple[RUXRRepository, Path]) -> None:
        """Test searching packages."""
        repo, _path = repository_shim
        if [entry.id for entry in repo.find(["demo"])] != ["demo"]:
            pytest.fail("Expect the 'demo' package.")
        if repo.find(["no-such-package"]):
            pytest.fail("Expect no package to be matched.")

    def test_get_metadata(
        self,
        repository_shim: tuple[RUXRRepository, Path],
    ) -> None:
        """Test fetching the package metadata."""
        repo, _path = repository_shim
        metadata = repo.get_metadata("demo")
        if metadata.id != "demo":
            pytest.fail(f"Expect the package id, got {metadata.id}")
        if metadata.pkg_license != "GPL-3.0":
            pytest.fail(f"Expect 'GPL-3.0', got {metadata.pkg_license}")
        if metadata.maintainers[0].name != "Tester":
            pytest.fail(f"Expect the maintainer, got {metadata.maintainers}")

    def test_get_unknown_metadata(
        self,
        repository_shim: tuple[RUXRRepository, Path],
    ) -> None:
        """Test fetching the metadata of an unknown package."""
        repo, _path = repository_shim
        with pytest.raises(RUXRError):
            repo.get_metadata("no-such-package")

    def test_get_metadata_with_invalid_id(
        self,
        repository_shim: tuple[RUXRRepository, Path],
    ) -> None:
        """Test that a package id cannot escape the pool directory."""
        repo, _path = repository_shim
        with pytest.raises(RUXRError):
            repo.get_metadata("../../etc/passwd")

    def test_download(
        self,
        repository_shim: tuple[RUXRRepository, Path],
    ) -> None:
        """Test downloading a package archive."""
        repo, path = repository_shim
        pkg_file = repo.download("demo", path)
        if pkg_file.name != "demo.rubp":
            pytest.fail(f"Expect 'demo.rubp', got {pkg_file.name}")
        if not pkg_file.is_file():
            pytest.fail(f"Expect {pkg_file} to be a file.")
        with zipfile.ZipFile(pkg_file) as archive:
            if "rubisco.json" not in archive.namelist():
                pytest.fail("Expect the package manifest in the archive.")

    def test_unreachable_repository(self) -> None:
        """Test a repository that refuses connections."""
        # Port 1 is not a service port, so the connection is refused.
        repo = RUXRRepository("http://127.0.0.1:1", "closed")
        with pytest.raises(RUXRError):
            repo.get_index()


class TestRepositoryConfig:
    """Test for the repository configuration."""

    @staticmethod
    def _set_repositories(
        monkeypatch: pytest.MonkeyPatch,
        value: object,
    ) -> None:
        """Override the 'repositories' configuration.

        Args:
            monkeypatch (pytest.MonkeyPatch): The pytest monkeypatch.
            value (object): The configured value.

        """
        monkeypatch.setitem(
            config_file.config,
            RUXR_REPOSITORIES_CONFIG_KEY,
            value,
        )

    def test_default(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test the fallback to the official repository."""
        self._set_repositories(monkeypatch, None)
        if repository_names() != ["official"]:
            pytest.fail(
                f"Expect the official repository, got {repository_names()}",
            )
        repos = get_repositories()
        if repos[0].url != RUXR_DEFAULT_REPOSITORY:
            pytest.fail(f"Expect the official url, got {repos[0].url}")

    def test_url_list(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test a list of repository URLs."""
        self._set_repositories(
            monkeypatch,
            [RUXR_DEFAULT_REPOSITORY, "http://127.0.0.1:1/ruxr/"],
        )
        repos = get_repositories()
        if [repo.name for repo in repos] != ["official", "127.0.0.1"]:
            pytest.fail(f"Expect derived names, got {[r.name for r in repos]}")
        # A trailing slash is dropped.
        if repos[1].url != "http://127.0.0.1:1/ruxr":
            pytest.fail(f"Expect a clean url, got {repos[1].url}")

    def test_url_mapping(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test a mapping of repository names to URLs."""
        self._set_repositories(
            monkeypatch,
            {"local": "http://127.0.0.1:1", "mirror": "http://localhost:2"},
        )
        if repository_names() != ["local", "mirror"]:
            pytest.fail(
                f"Expect the configured names, got {repository_names()}",
            )

    def test_select_by_name(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test selecting a repository by name."""
        self._set_repositories(
            monkeypatch,
            {"local": "http://127.0.0.1:1", "other": "http://localhost:2"},
        )
        repos = get_repositories("local")
        if len(repos) != 1 or repos[0].url != "http://127.0.0.1:1":
            pytest.fail(f"Expect the local repository, got {repos}")

    def test_select_by_url(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test selecting a repository by URL."""
        self._set_repositories(monkeypatch, {"local": "http://127.0.0.1:1/"})
        repos = get_repositories("http://127.0.0.1:1")
        if len(repos) != 1 or repos[0].name != "local":
            pytest.fail(f"Expect the local repository, got {repos}")

    def test_select_unknown(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test selecting a repository that is not configured."""
        self._set_repositories(monkeypatch, {"local": "http://127.0.0.1:1"})
        with pytest.raises(RUXRError) as excinfo:
            get_repositories("nope")
        if "local" not in excinfo.value.hint:
            pytest.fail(
                f"Expect the configured names in {excinfo.value.hint!r}",
            )

    def test_bad_type(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test a 'repositories' value of an unsupported type."""
        self._set_repositories(monkeypatch, 42)
        with pytest.raises(RUXRError):
            get_repositories()

    def test_bad_list_item(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test a 'repositories' list holding non-strings."""
        self._set_repositories(monkeypatch, ["http://127.0.0.1:1", 42])
        with pytest.raises(RUXRError):
            get_repositories()

    def test_empty_mapping(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test an empty mapping falls back to the official one."""
        self._set_repositories(monkeypatch, {})
        if repository_names() != ["official"]:
            pytest.fail(
                f"Expect the official repository, got {repository_names()}",
            )
