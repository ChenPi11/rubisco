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

"""Test for the RUXR pool data model."""

from typing import cast

import pytest

from rubisco.lib.exceptions import RUXRError
from rubisco.lib.version import Version
from rubisco.ruxr.pool import PackageMetadata, ReleaseEntry, ReleaseIndex

# The shape of a real Release.json file.
RELEASE_DATA: dict[str, object] = {
    "pool": {
        "subpackages": {
            "name": "Subpackages",
            "description": "Rubisco subpackage manager.",
            "latest-version": "0.1.0",
            "first-maintainer": "The C++ Plus Project",
            "icon": "https://avatars.githubusercontent.com/u/130828670",
            "tags": ["rubisco", "subpackages"],
        },
        "cppp-srcdist": {
            "name": "Source distrobution builder",
            "description": "Rubisco source package builder.",
            "latest-version": "0.2.0",
            "first-maintainer": "ChenPi11",
            "icon": None,
            "tags": ["rubisco", "tarball", "srcpkg"],
        },
    },
}

# The shape of a real pool/<id>/rubisco.json file. Note that the
# repository file does not contain the package id.
METADATA_DATA: dict[str, object] = {
    "name": "Source distrobution builder",
    "description": "Rubisco source package builder.",
    "icon": None,
    "maintainers": [
        {
            "name": "The C++ Plus Project",
            "avatar": "https://github.com/cppp-project.png",
            "homepage": "https://github.com/cppp-project",
        },
        {
            "name": "ChenPi11",
            "email": "wushengwuxi-msctinoulk@outlook.com",
            "avatar": "https://github.com/ChenPi11.png",
            "homepage": "https://github.com/ChenPi11",
        },
    ],
    "versions": [
        {
            "version": "0.1.0",
            "date": "2025-07-24",
            "url": "https://example.com/demo.rubp",
        },
    ],
    "license": "GPL-3.0",
    "homepage": "https://github.com/cppp-project/rubisco",
    "tags": ["rubisco", "tarball", "srcpkg"],
    "deps": [
        {
            "name": "pygit2",
            "version": ">=1.18.1",
            "url": "https://pypi.org/project/pygit2",
            "section": "pypi",
            "marker": "",
        },
    ],
    "latest-release": "https://example.com/latest.rubp",
    # Not part of the schema. Unknown keys must be ignored.
    "version": "0.1.0",
}


class TestReleaseIndex:
    """Test for the Release.json data model."""

    def test_from_dict(self) -> None:
        """Test parsing a valid package index."""
        index = ReleaseIndex.from_dict(RELEASE_DATA, "https://example.com")
        expected = len(cast("dict[str, object]", RELEASE_DATA["pool"]))
        if len(index) != expected:
            pytest.fail(f"Expect {expected} packages, got {len(index)}")
        entry = index.get("subpackages")
        if entry.name != "Subpackages":
            pytest.fail(f"Expect 'Subpackages', got {entry.name}")
        if entry.latest_version != Version("0.1.0"):
            pytest.fail(f"Expect 0.1.0, got {entry.latest_version}")
        if entry.icon is None:
            pytest.fail("Expect an icon url.")
        if entry.tags != ["rubisco", "subpackages"]:
            pytest.fail(f"Expect tags, got {entry.tags}")

    def test_get_is_case_insensitive(self) -> None:
        """Test that the lookup falls back to a case-insensitive one."""
        index = ReleaseIndex.from_dict(RELEASE_DATA)
        if index.get("SubPackages").id != "subpackages":
            pytest.fail("Expect the canonical package id.")

    def test_get_missing_package(self) -> None:
        """Test getting a package that does not exist."""
        index = ReleaseIndex.from_dict(RELEASE_DATA)
        with pytest.raises(RUXRError):
            index.get("no-such-package")

    def test_contains(self) -> None:
        """Test the membership check."""
        index = ReleaseIndex.from_dict(RELEASE_DATA)
        if "cppp-srcdist" not in index:
            pytest.fail("Expect 'cppp-srcdist' to be in the index.")
        if "no-such-package" in index:
            pytest.fail("Expect 'no-such-package' not to be in the index.")
        if None in index:
            pytest.fail("Expect a non-string value not to be in the index.")

    def test_search_without_pattern(self) -> None:
        """Test that an empty pattern list matches everything."""
        index = ReleaseIndex.from_dict(RELEASE_DATA)
        if len(index.search([])) != len(index):
            pytest.fail("Expect all packages to be matched.")

    def test_search(self) -> None:
        """Test searching packages by id, tag and description."""
        index = ReleaseIndex.from_dict(RELEASE_DATA)
        matched = index.search(["srcpkg"])
        if [entry.id for entry in matched] != ["cppp-srcdist"]:
            pytest.fail(f"Expect one package, got {matched}")
        # 'subpackages' only matches the id, not the description.
        if [entry.id for entry in index.search(["^subpackages$"])] != [
            "subpackages",
        ]:
            pytest.fail("Expect the id to be searchable.")

    def test_search_invalid_pattern(self) -> None:
        """Test searching with an invalid regular expression."""
        index = ReleaseIndex.from_dict(RELEASE_DATA)
        with pytest.raises(RUXRError):
            index.search(["["])

    def test_missing_pool_key(self) -> None:
        """Test parsing data without the 'pool' mapping."""
        with pytest.raises(RUXRError):
            ReleaseIndex.from_dict({"packages": {}}, "https://example.com")

    def test_pool_is_not_a_mapping(self) -> None:
        """Test parsing a 'pool' key that is not a mapping."""
        with pytest.raises(RUXRError):
            ReleaseIndex.from_dict({"pool": []}, "https://example.com")

    def test_entry_is_not_a_mapping(self) -> None:
        """Test parsing a pool entry that is not a mapping."""
        with pytest.raises(RUXRError):
            ReleaseIndex.from_dict({"pool": {"demo": 1}})

    def test_bad_field_type(self) -> None:
        """Test that the data source is reported on parse errors."""
        data: dict[str, object] = {
            "pool": {
                "demo": {
                    "name": "Demo",
                    "latest-version": {"broken": True},
                },
            },
        }
        with pytest.raises(RUXRError) as excinfo:
            ReleaseIndex.from_dict(data, "https://example.com/Release.json")
        if "https://example.com/Release.json" not in str(excinfo.value):
            pytest.fail(f"Expect the data source in {excinfo.value!s}")


class TestPackageMetadata:
    """Test for the package metadata data model."""

    def test_from_dict(self) -> None:
        """Test parsing valid package metadata."""
        metadata = PackageMetadata.from_dict(METADATA_DATA, "cppp-srcdist")
        if metadata.id != "cppp-srcdist":
            pytest.fail(f"Expect the package id, got {metadata.id}")
        if metadata.pkg_license != "GPL-3.0":
            pytest.fail(f"Expect 'GPL-3.0', got {metadata.pkg_license}")
        if metadata.latest_version is None:
            pytest.fail("Expect a latest version.")
        if metadata.latest_version.version != Version("0.1.0"):
            pytest.fail(f"Expect 0.1.0, got {metadata.latest_version}")
        if len(metadata.deps) != 1:
            pytest.fail(f"Expect one dependency, got {metadata.deps}")
        if metadata.deps[0].section != "pypi":
            pytest.fail(f"Expect 'pypi', got {metadata.deps[0].section}")

    def test_maintainers(self) -> None:
        """Test that a missing maintainer key stays None, not 'None'."""
        metadata = PackageMetadata.from_dict(METADATA_DATA, "cppp-srcdist")
        expected = len(cast("list[object]", METADATA_DATA["maintainers"]))
        if len(metadata.maintainers) != expected:
            pytest.fail(
                f"Expect {expected} maintainers, got {metadata.maintainers}",
            )
        first = metadata.maintainers[0]
        if first.email is not None:
            pytest.fail(f"Expect no email, got {first.email!r}")
        if first.name != "The C++ Plus Project":
            pytest.fail(f"Expect the maintainer name, got {first.name}")
        if metadata.maintainers[1].email is None:
            pytest.fail("Expect the maintainer email.")

    def test_download_url_prefers_the_version_url(self) -> None:
        """Test that the url of the latest version wins."""
        metadata = PackageMetadata.from_dict(METADATA_DATA, "cppp-srcdist")
        if metadata.download_url != "https://example.com/demo.rubp":
            pytest.fail(f"Expect the version url, got {metadata.download_url}")

    def test_download_url_falls_back_to_latest_release(self) -> None:
        """Test that 'latest-release' is used as a fallback."""
        data = dict(METADATA_DATA)
        data["versions"] = [{"version": "0.1.0", "date": "2025-07-24"}]
        metadata = PackageMetadata.from_dict(data, "cppp-srcdist")
        if metadata.download_url != "https://example.com/latest.rubp":
            pytest.fail(f"Expect the fallback url, got {metadata.download_url}")

    def test_download_url_missing(self) -> None:
        """Test a package without any download url."""
        metadata = PackageMetadata.from_dict(
            {"name": "Demo", "versions": []},
            "demo",
        )
        if metadata.latest_version is not None:
            pytest.fail("Expect no latest version.")
        if metadata.download_url:
            pytest.fail(f"Expect no download url, got {metadata.download_url}")

    def test_entry_defaults(self) -> None:
        """Test parsing an entry that only has the mandatory keys."""
        entry = ReleaseEntry.from_dict(
            {"name": "Demo", "description": "A demo.", "id": "demo"},
        )
        if entry.id != "demo":
            pytest.fail(f"Expect 'demo', got {entry.id}")
        if entry.tags:
            pytest.fail(f"Expect no tags, got {entry.tags}")
        if entry.latest_version != Version("0.0.0"):
            pytest.fail(f"Expect 0.0.0, got {entry.latest_version}")
