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

"""Test for the argument parser generated from the CommandEventFS."""

import argparse

import pytest

from rubisco.cli.main.arg_parser import get_arg_parser, init_arg_parser

# The exit code argparse uses when a command line cannot be parsed.
EXIT_PARSE_ERROR = 2

# Build the parser once for this module: init_arg_parser() works on the
# global CommandEventFS, and gen_argparse() caches its subparsers by
# path, so the parser must not be built twice in one process.
init_arg_parser()
ARG_PARSER: argparse.ArgumentParser = get_arg_parser()


class TestRequiredCommand:
    """Test naming a missing or an unknown command."""

    @staticmethod
    def test_missing_command(capsys: pytest.CaptureFixture[str]) -> None:
        """Test that a missing command is named in the error message.

        Args:
            capsys (pytest.CaptureFixture[str]): The capture fixture.

        """
        with pytest.raises(SystemExit) as exc_info:
            ARG_PARSER.parse_args([])
        if exc_info.value.code != EXIT_PARSE_ERROR:
            pytest.fail(
                f"Expect the exit code {EXIT_PARSE_ERROR},"
                f" got {exc_info.value.code}",
            )
        err = capsys.readouterr().err
        if "the following arguments are required: command" not in err:
            pytest.fail(f"Expect the missing command name, got: {err!r}")

    @staticmethod
    def test_unknown_command(capsys: pytest.CaptureFixture[str]) -> None:
        """Test that an unknown command is named in the error message.

        Args:
            capsys (pytest.CaptureFixture[str]): The capture fixture.

        """
        with pytest.raises(SystemExit) as exc_info:
            ARG_PARSER.parse_args(["no-such-command"])
        if exc_info.value.code != EXIT_PARSE_ERROR:
            pytest.fail(
                f"Expect the exit code {EXIT_PARSE_ERROR},"
                f" got {exc_info.value.code}",
            )
        err = capsys.readouterr().err
        if "argument command: invalid choice" not in err:
            pytest.fail(f"Expect the command name, got: {err!r}")
