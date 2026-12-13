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

"""Test rubisco.lib.process."""

from __future__ import annotations

import sys
import typing

import pytest

from rubisco.lib.process import Process
from rubisco.lib.pty import PTY_SUPPORTED
from rubisco.shared.ktrigger import IKernelTrigger, ktriggers

if typing.TYPE_CHECKING:
    from rubisco.lib.process import Process as ProcessType

_TEST_TRIGGER_ID = "test-process-output"


class _RecordingTrigger(IKernelTrigger):
    """Record subprocess output events."""

    def __init__(self) -> None:
        """Initialize the trigger."""
        super().__init__()
        self.chunks: list[tuple[str, str]] = []
        self.ends: list[str] = []

    def on_process_output(
        self,
        *,
        proc: ProcessType,
        stream: str,
        chunk: str,
    ) -> None:
        """Record an output chunk."""
        _ = proc
        self.chunks.append((stream, chunk))

    def on_process_output_end(
        self,
        *,
        proc: ProcessType,
        stream: str,
    ) -> None:
        """Record the end of an output stream."""
        _ = proc
        self.ends.append(stream)


class TestProcessOutputForwarding:
    """Test forwarding subprocess output through ktrigger."""

    @pytest.mark.skipif(not PTY_SUPPORTED, reason="PTY is not supported.")
    def test_run_forwards_pty_output(self) -> None:
        """Test that run() forwards pseudo-terminal output."""
        trigger = _RecordingTrigger()
        ktriggers[_TEST_TRIGGER_ID] = trigger
        try:
            code = "import sys; print('hello'); print(sys.stdout.isatty())"
            ret = Process([sys.executable, "-c", code]).run(use_pty=True)

            text = "".join(chunk for _stream, chunk in trigger.chunks)
            if ret != 0 or "hello" not in text or "True" not in text:
                raise AssertionError
            if "pty" not in trigger.ends:
                raise AssertionError
        finally:
            ktriggers.pop(_TEST_TRIGGER_ID, None)

    def test_run_falls_back_to_stdout(self, capfd: pytest.CaptureFixture[str]) -> None:
        """Test that output is written to stdout without a ktrigger."""
        ktriggers.pop(_TEST_TRIGGER_ID, None)

        code = "import sys; sys.stdout.write('fallback')"
        ret = Process([sys.executable, "-c", code]).run(use_pty=False)

        captured = capfd.readouterr()
        if ret != 0 or "fallback" not in captured.out:
            raise AssertionError


class TestProcessPopen:
    """Test popen() capture behavior."""

    def test_captures_large_output(self) -> None:
        """Test that large output does not deadlock."""
        code = "import sys; sys.stdout.write('x' * 200000)"
        stdout, stderr, ret = Process([sys.executable, "-c", code]).popen()

        if ret != 0 or len(stdout.strip()) != 200000 or stderr != "":
            raise AssertionError

    def test_captures_stdout_and_stderr(self) -> None:
        """Test separating stdout and stderr."""
        code = "import sys; print('out'); print('err', file=sys.stderr)"
        stdout, stderr, ret = Process([sys.executable, "-c", code]).popen()

        if ret != 0 or stdout.strip() != "out" or stderr.strip() != "err":
            raise AssertionError
