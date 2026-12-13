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

"""Test rubisco.cli.process_output."""

from rubisco.lib.process_output import (
    ProcessOutputBuffer,
    sanitize_line,
    strip_ansi,
)


class TestProcessOutput:
    """Test subprocess output cleaning."""

    def test_strip_ansi(self) -> None:
        """Test removing ANSI sequences."""
        text = "\x1b[31mred\x1b[0m \x1b]0;title\x07text"
        if strip_ansi(text) != "red text":
            raise AssertionError

    def test_sanitize_carriage_return(self) -> None:
        """Test keeping only the last carriage-return segment."""
        if sanitize_line("50%\r100%") != "100%":
            raise AssertionError

    def test_sanitize_backspace(self) -> None:
        """Test applying backspaces."""
        if sanitize_line("ab\x08c") != "ac":
            raise AssertionError

    def test_sanitize_control_characters(self) -> None:
        """Test removing control characters."""
        result = sanitize_line("a\x07b\x00c\x1b[2Kd")
        if result != "abcd":
            raise AssertionError

    def test_buffer_feed_and_flush(self) -> None:
        """Test buffering complete and incomplete lines."""
        buffer = ProcessOutputBuffer()
        if buffer.feed("hello\nwor") != ["hello"]:
            raise AssertionError
        if buffer.feed("ld\n") != ["world"]:
            raise AssertionError
        if buffer.flush() != []:
            raise AssertionError

        if buffer.feed("tail") != []:
            raise AssertionError
        if buffer.flush() != ["tail"]:
            raise AssertionError

    def test_sanitize_keep_sgr(self) -> None:
        """Test keeping color and text-effect sequences."""
        text = "\x1b]0;title\x07\x1b[1;31mbold\x1b[0m"
        if sanitize_line(text, keep_sgr=True) != "\x1b[1;31mbold\x1b[0m":
            raise AssertionError

    def test_sanitize_keep_sgr_backspace(self) -> None:
        """Test that backspace removes the previous character, not style."""
        text = "\x1b[31mab\x08c"
        if sanitize_line(text, keep_sgr=True) != "\x1b[31mac":
            raise AssertionError

    def test_buffer_keep_sgr_across_lines(self) -> None:
        """Test that styles continue onto the following lines."""
        buffer = ProcessOutputBuffer(keep_sgr=True)
        lines = buffer.feed("\x1b[31mred\nstill red\n\x1b[0mplain\n")
        if lines != [
            "\x1b[31mred",
            "\x1b[31mstill red",
            "\x1b[31m\x1b[0mplain",
        ]:
            raise AssertionError

    def test_buffer_strips_sgr_by_default(self) -> None:
        """Test that styles are removed unless requested."""
        buffer = ProcessOutputBuffer()
        if buffer.feed("\x1b[31mred\x1b[0m\n") != ["red"]:
            raise AssertionError
