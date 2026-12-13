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

"""Test for the argument parser generated from the CommandEventFS."""

import argparse

import pytest

from rubisco.cli.main.arg_parser import get_arg_parser, init_arg_parser
from rubisco.cli.main.builtin_cmds import (
    DEFAULT_COMMAND,
    register_builtin_cmds,
)
from rubisco.cli.main.extman_cmds import register_extman_cmds

# The exit code argparse uses when a command line cannot be parsed.
EXIT_PARSE_ERROR = 2

# Build the parser once for this module: init_arg_parser() works on the
# global CommandEventFS, and gen_argparse() caches its subparsers by
# path, so the parser must not be built twice in one process. The
# commands come first, because get_arg_parser() looks up the default
# command, and the 'ext' subdirectory needs its own commands to require
# one.
init_arg_parser()
register_builtin_cmds()
register_extman_cmds()
ARG_PARSER: argparse.ArgumentParser = get_arg_parser()


class TestCommandSelection:
    """Test the command a command line selects."""

    @staticmethod
    def test_default_command() -> None:
        """Test that a command line without a command runs the default."""
        args = ARG_PARSER.parse_args([])
        callback = getattr(args, "callback", None)
        if callback is None:
            pytest.fail("Expect a default callback, but there is none.")
        expected = ARG_PARSER.parse_args([DEFAULT_COMMAND]).callback
        if callback is not expected:
            pytest.fail(
                f"Expect the default command '{DEFAULT_COMMAND}',"
                f" got another callback: {callback!r}",
            )

    @staticmethod
    def test_subdirectory_requires_command(
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """Test that a subdirectory without a command is still an error.

        Args:
            capsys (pytest.CaptureFixture[str]): The capture fixture.

        """
        with pytest.raises(SystemExit) as exc_info:
            ARG_PARSER.parse_args(["ext"])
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
