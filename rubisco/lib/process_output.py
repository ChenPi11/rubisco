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

"""Process output forwarding and terminal-safe cleaning."""

from __future__ import annotations

import codecs
import re
import sys
from typing import TYPE_CHECKING

from rubisco.config import DEFAULT_CHARSET
from rubisco.shared.ktrigger import (
    IKernelTrigger,
    ProcessStream,
    call_ktrigger,
    ktrigger_has_handler,
)

if TYPE_CHECKING:
    from rubisco.lib.process import Process

__all__ = [
    "OutputForwarder",
    "ProcessOutputBuffer",
    "sanitize_line",
    "strip_ansi",
]


def _write_raw(stream: ProcessStream, text: str) -> None:
    target = sys.stderr if stream == "stderr" else sys.stdout
    target.write(text)
    target.flush()


class OutputForwarder:  # pylint: disable=too-many-instance-attributes
    """Decode subprocess bytes and forward them as text."""

    def __init__(
        self,
        proc: Process,
        stream: ProcessStream,
        *,
        forward: bool,
        capture: bool,
    ) -> None:
        """Initialize the forwarder.

        Args:
            proc (Process): The process that produces the output.
            stream (ProcessStream): The output stream name.
            forward (bool): Forward the output to the kernel trigger.
            capture (bool): Capture the output for the caller.

        """
        self._proc = proc
        self._stream: ProcessStream = stream
        self._forward = forward
        self._capture = capture
        self._decoder = codecs.getincrementaldecoder(DEFAULT_CHARSET)(
            errors="replace",
        )
        self._chunks: list[str] = []
        self._finished = False
        self._has_handler = forward and ktrigger_has_handler(
            "on_process_output",
        )

    def feed(self, data: bytes) -> None:
        """Decode a byte chunk and emit its text."""
        self._emit(self._decoder.decode(data))

    def finish(self) -> str:
        """Flush the decoder and return the captured text."""
        if self._finished:
            return "".join(self._chunks)
        self._finished = True
        self._emit(self._decoder.decode(b"", final=True))
        if self._forward and self._has_handler:
            call_ktrigger(
                IKernelTrigger.on_process_output_end,
                proc=self._proc,
                stream=self._stream,
            )
        return "".join(self._chunks)

    def _emit(self, text: str) -> None:
        if not text:
            return
        if self._capture:
            self._chunks.append(text)
        if not self._forward:
            return
        if self._has_handler:
            call_ktrigger(
                IKernelTrigger.on_process_output,
                proc=self._proc,
                stream=self._stream,
                chunk=text,
            )
        else:
            _write_raw(self._stream, text)


# CSI, OSC and two-character escape sequences.
_ANSI_SEQUENCE = re.compile(
    r"\x1b(?:"
    r"\[[0-?]*[ -/]*[@-~]"
    r"|\][^\x07\x1b]*(?:\x07|\x1b\\)"
    r"|[@-_]"
    r")",
)

# C0 control characters, excluding \n and \t.
_CONTROL_CHARACTER = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

# SGR sequences only carry colors and text effects. They are safe to keep.
_SGR_SEQUENCE = re.compile(r"\x1b\[[0-?]*[ -/]*m")

# SGR sequences or C0 control characters, excluding \n and \t.
_SGR_OR_CONTROL = re.compile(
    r"\x1b\[[0-?]*[ -/]*m"
    r"|[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]",
)

# SGR sequences or single characters, used for backspace handling.
_SGR_OR_CHARACTER = re.compile(r"\x1b\[[0-?]*[ -/]*m|.", re.DOTALL)

# Avoid unbounded memory usage for output without newlines.
_MAX_PENDING_LENGTH = 1024 * 1024


def strip_ansi(text: str) -> str:
    """Remove ANSI escape sequences from text.

    Args:
        text (str): The text to clean.

    Returns:
        str: The text without ANSI escape sequences.

    """
    return _ANSI_SEQUENCE.sub("", text)


def _keep_sgr_sequence(match: re.Match[str]) -> str:
    sequence = match.group(0)
    if _SGR_SEQUENCE.fullmatch(sequence):
        return sequence
    return ""


def _strip_non_sgr_ansi(text: str) -> str:
    return _ANSI_SEQUENCE.sub(_keep_sgr_sequence, text)


def _remove_control_keep_sgr(text: str) -> str:
    return _SGR_OR_CONTROL.sub(_keep_sgr_sequence, text)


def _apply_backspaces(text: str) -> str:
    result: list[str] = []
    for char in text:
        if char == "\x08":
            if result:
                result.pop()
            continue
        result.append(char)
    return "".join(result)


def _apply_backspaces_keep_sgr(text: str) -> str:
    result: list[str] = []
    for piece in _SGR_OR_CHARACTER.findall(text):
        if piece == "\x08":
            for index in range(len(result) - 1, -1, -1):
                if not _SGR_SEQUENCE.fullmatch(result[index]):
                    del result[index]
                    break
            continue
        result.append(piece)
    return "".join(result)


def _sgr_has_reset(sequence: str) -> bool:
    params = sequence[2:-1]
    if not params:
        return True
    parts = params.split(";")
    index = 0
    while index < len(parts):
        part = parts[index]
        if part in ("", "0"):
            return True
        if part in ("38", "48", "58"):
            if index + 1 < len(parts) and parts[index + 1] == "5":
                index += 3
            elif index + 1 < len(parts) and parts[index + 1] == "2":
                index += 5
            else:
                index += 1
            continue
        index += 1
    return False


def sanitize_line(line: str, *, keep_sgr: bool = False) -> str:
    """Remove terminal control characters from one output line.

    Args:
        line (str): The line to clean.
        keep_sgr (bool): Keep color and text-effect sequences.
            Defaults to False.

    Returns:
        str: The cleaned line.

    """
    line = line.rstrip("\r")
    if "\r" in line:
        line = line.rsplit("\r", 1)[-1]
    if keep_sgr:
        line = _strip_non_sgr_ansi(line)
        line = _apply_backspaces_keep_sgr(line)
        return _remove_control_keep_sgr(line)
    line = strip_ansi(line)
    line = _apply_backspaces(line)
    return _CONTROL_CHARACTER.sub("", line)


class ProcessOutputBuffer:
    """Buffer subprocess chunks and emit terminal-safe complete lines."""

    def __init__(self, *, keep_sgr: bool = False) -> None:
        """Initialize the buffer.

        Args:
            keep_sgr (bool): Keep color and text-effect sequences.
                Defaults to False.

        """
        self._pending = ""
        self._keep_sgr = keep_sgr
        self._sgr_state: list[str] = []

    def _clean(self, line: str) -> str:
        line = sanitize_line(line, keep_sgr=self._keep_sgr)
        if not self._keep_sgr:
            return line
        prefix = "".join(self._sgr_state)
        self._update_sgr_state(line)
        return prefix + line if prefix else line

    def _update_sgr_state(self, line: str) -> None:
        for match in _SGR_SEQUENCE.finditer(line):
            sequence = match.group(0)
            if _sgr_has_reset(sequence):
                self._sgr_state.clear()
            self._sgr_state.append(sequence)

    def feed(self, chunk: str) -> list[str]:
        """Add a chunk and return the completed lines.

        Args:
            chunk (str): The output chunk.

        Returns:
            list[str]: The completed and cleaned lines.

        """
        self._pending += chunk
        lines: list[str] = []
        while "\n" in self._pending:
            line, self._pending = self._pending.split("\n", 1)
            lines.append(self._clean(line))
        if len(self._pending) > _MAX_PENDING_LENGTH:
            lines.append(self._clean(self._pending))
            self._pending = ""
        return lines

    def flush(self) -> list[str]:
        """Return the unfinished trailing line.

        Returns:
            list[str]: The cleaned trailing line, or an empty list.

        """
        if not self._pending:
            return []
        line = self._clean(self._pending)
        self._pending = ""
        return [line]
