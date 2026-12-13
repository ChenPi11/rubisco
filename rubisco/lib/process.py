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

"""Rubisco process control."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path
from subprocess import PIPE, STDOUT, Popen
from threading import Thread
from typing import IO, TYPE_CHECKING, Any, cast

from rubisco.config import DEFAULT_CHARSET
from rubisco.lib.command import command
from rubisco.lib.exceptions import RUShellExecutionError
from rubisco.lib.fileutil import TemporaryObject
from rubisco.lib.l10n import _
from rubisco.lib.log import logger
from rubisco.lib.process_output import OutputForwarder
from rubisco.lib.pty import PTY_SUPPORTED, Pty
from rubisco.shared.ktrigger import IKernelTrigger, call_ktrigger

if TYPE_CHECKING:
    import io
    from collections.abc import Iterable

if sys.platform != "cygwin":
    import psutil

__all__ = [
    "Process",
    "capture_process_output_enabled",
    "is_valid_pid",
    "set_capture_process_output",
]

_READ_BUFSIZE = 65536
_READER_JOIN_TIMEOUT = 1.0
_STDERR_FORWARD = 0
_STDERR_CAPTURE = 1
_STDERR_MERGE = 2

_capture_process_output = True  # pylint: disable=invalid-name


def set_capture_process_output(*, enabled: bool) -> None:
    """Enable or disable forwarding subprocess output through ktrigger.

    Args:
        enabled (bool): True to capture and forward the output.

    """
    global _capture_process_output  # pylint: disable=global-statement # noqa: PLW0603
    _capture_process_output = enabled


def capture_process_output_enabled() -> bool:
    """Check if subprocess output should be forwarded through ktrigger.

    Returns:
        bool: True if the output should be captured and forwarded.

    """
    return _capture_process_output


def get_system_shell() -> str:
    """Get the system shell.

    Returns:
        str: The system shell.

    """
    if os.name == "nt":
        return os.environ.get("COMSPEC", "cmd.exe")
    return os.environ.get("SHELL", "/bin/sh")


def _should_use_pty(*, use_pty: bool | None) -> bool:
    if use_pty is None:
        return PTY_SUPPORTED and sys.stdout.isatty()
    return use_pty and PTY_SUPPORTED


def _terminal_size() -> tuple[int, int]:
    size = shutil.get_terminal_size()
    return size.lines, size.columns


def _stdout_argument(*, stdout: bool, forward: bool) -> int | IO[Any] | None:
    return PIPE if stdout or forward else None


def _stderr_argument(*, stderr: int, forward: bool) -> int | IO[Any] | None:
    if stderr == _STDERR_CAPTURE:
        return PIPE
    if stderr == _STDERR_MERGE:
        return STDOUT
    return PIPE if forward else None


def _capture_result(
    forwarder: OutputForwarder | None,
    *,
    capture: bool,
) -> str:
    if forwarder is None or not capture:
        return ""
    return forwarder.finish()


def _pump_pty(pty_dev: Pty, forwarder: OutputForwarder) -> None:
    try:
        while (data := pty_dev.read()) is not None:
            forwarder.feed(data)
    finally:
        forwarder.finish()


def _pump_pipe(
    pipe: IO[bytes] | None,
    forwarder: OutputForwarder,
) -> None:
    if pipe is None:
        return
    reader = cast("io.BufferedReader", pipe)
    try:
        while data := reader.read1(_READ_BUFSIZE):
            forwarder.feed(data)
    finally:
        pipe.close()
        forwarder.finish()


def _start_reader(
    pipe: IO[bytes] | None,
    forwarder: OutputForwarder,
) -> Thread:
    reader = Thread(target=_pump_pipe, args=(pipe, forwarder), daemon=True)
    reader.start()
    return reader


def _join_readers(readers: Iterable[Thread]) -> None:
    for reader in readers:
        reader.join()


class Process:
    """Process controler.

    When output forwarding is enabled, the process is attached to a
    pseudo-terminal so the child process believes it runs inside a TTY.
    Otherwise its stdin/stdout/stderr are inherited from the parent.
    """

    origin_cmd: str  # For UCI's output.
    cmd: str
    cwd: Path
    process: Popen[bytes]
    _tempfile: TemporaryObject | None
    _pty: Pty | None
    shell: str | None

    def __init__(
        self,
        cmd: Iterable[object] | str,
        cwd: Path | None = None,
        shell: str | None = get_system_shell(),
    ) -> None:
        """Prepare to run a process."""
        if cwd is None:
            cwd = Path.cwd()

        self.shell = shell

        if isinstance(cmd, str) and "\n" in cmd:
            self._tempfile = TemporaryObject.new_file(suffix=".bat")
            self._tempfile.path.write_text(
                f"{cmd}\n",
                encoding=DEFAULT_CHARSET,
            )
            self._tempfile.path.chmod(0o755)
            self.cmd = command([self.shell, str(self._tempfile.path)])
        else:
            self.cmd = command(cmd)
            self._tempfile = None
        self.origin_cmd = command(cmd)
        self.cwd = cwd
        self._pty = None

    def _run_with_inherited_streams(self) -> int:
        with Popen(  # noqa: S602
            self.cmd,  # The executed command should be output.
            shell=True,  # We are not responsible for security.
            cwd=str(self.cwd),
            stdin=None,
            stdout=None,
            stderr=None,
        ) as self.process:
            return self.process.wait()

    def _start_pty_reader(self, pty_dev: Pty) -> Thread:
        forwarder = OutputForwarder(
            self,
            "pty",
            forward=True,
            capture=False,
        )
        reader = Thread(
            target=_pump_pty,
            args=(pty_dev, forwarder),
            daemon=True,
        )
        reader.start()
        return reader

    def _run_with_spawned_pty(self, pty_dev: Pty) -> int:
        self._pty = pty_dev
        try:
            pty_dev.spawn(self.cmd, cwd=str(self.cwd))
            reader = self._start_pty_reader(pty_dev)
            try:
                ret = pty_dev.wait()
            except BaseException:
                pty_dev.terminate()
                raise
            finally:
                reader.join(timeout=_READER_JOIN_TIMEOUT)
            return ret
        finally:
            self._pty = None

    def _run_with_fd_pty(self, pty_dev: Pty) -> int:
        with Popen(  # noqa: S602
            self.cmd,  # The executed command should be output.
            shell=True,  # We are not responsible for security.
            cwd=str(self.cwd),
            stdin=None,
            stdout=pty_dev.slave_fd,
            stderr=pty_dev.slave_fd,
        ) as self.process:
            pty_dev.close_slave()
            reader = self._start_pty_reader(pty_dev)
            try:
                ret = self.process.wait()
            except BaseException:
                self.process.terminate()
                self.process.wait()
                raise
            finally:
                reader.join(timeout=_READER_JOIN_TIMEOUT)
            return ret

    def _run_with_pty(self) -> int:
        pty_dev = Pty()
        try:
            pty_dev.resize(*_terminal_size())
            if pty_dev.owns_process:
                return self._run_with_spawned_pty(pty_dev)
            return self._run_with_fd_pty(pty_dev)
        finally:
            pty_dev.close()

    def run(
        self,
        *,
        fail_on_error: bool = True,
        forward: bool | None = None,
        use_pty: bool | None = None,
    ) -> int:
        """Run the process.

        Args:
            fail_on_error (bool): Raise exception on error.
            forward (bool | None): Forward the output to the kernel trigger.
                Defaults to the global capture setting.
            use_pty (bool | None): Run the process in a pseudo-terminal.
                Defaults to True on supported platforms when stdout is a TTY.

        Returns:
            int: The return code.

        """
        if forward is None:
            forward = capture_process_output_enabled()

        logger.debug(
            "Executing: %s cwd=%s\n%s",
            repr(self.cmd),
            self.cwd,
            self.origin_cmd,
        )
        call_ktrigger(IKernelTrigger.pre_exec_process, proc=self)
        if forward and _should_use_pty(use_pty=use_pty):
            ret = self._run_with_pty()
        else:
            ret = self._run_with_inherited_streams()
        raise_exc = ret != 0 and fail_on_error
        call_ktrigger(
            IKernelTrigger.post_exec_process,
            proc=self,
            retcode=ret,
            raise_exc=raise_exc,
        )
        if raise_exc:
            raise RUShellExecutionError(
                _("Shell execution error."),  # type: ignore[arg-type]
                retcode=ret,
            )

        return ret

    @staticmethod
    def _terminate_on_error(process: Popen[bytes]) -> None:
        process.terminate()
        process.wait()

    def _start_popen_readers(
        self,
        *,
        stdout_arg: int | IO[Any] | None,
        stderr_arg: int | IO[Any] | None,
        stdout: bool,
        stderr: int,
    ) -> tuple[list[Thread], OutputForwarder | None, OutputForwarder | None]:
        readers: list[Thread] = []
        stdout_forwarder: OutputForwarder | None = None
        stderr_forwarder: OutputForwarder | None = None
        if stdout_arg == PIPE:
            stdout_forwarder = OutputForwarder(
                self,
                "stdout",
                forward=not stdout,
                capture=stdout,
            )
            readers.append(
                _start_reader(self.process.stdout, stdout_forwarder),
            )
        if stderr_arg == PIPE:
            stderr_forwarder = OutputForwarder(
                self,
                "stderr",
                forward=stderr != _STDERR_CAPTURE,
                capture=stderr == _STDERR_CAPTURE,
            )
            readers.append(
                _start_reader(self.process.stderr, stderr_forwarder),
            )
        return readers, stdout_forwarder, stderr_forwarder

    def _wait_popen(self, readers: list[Thread]) -> int:
        try:
            return self.process.wait()
        except BaseException:
            self._terminate_on_error(self.process)
            raise
        finally:
            _join_readers(readers)

    def popen(
        self,
        *,
        stdout: bool = True,
        stderr: int = 1,
        fail_on_error: bool = True,
        show_step: bool = True,
        forward: bool | None = None,
    ) -> tuple[str, str, int]:
        """Run the command and return the stdout and stderr.

        Args:
            stdout (bool, optional): Return stdout. Defaults to True.
            stderr (int, optional): Return stderr. If 0, stderr will output.
                If 1, stderr will be returned. If 2, stderr will be redirected
                to stdout. Defaults to 1.
            fail_on_error (bool, optional): Raise an exception if return
                code != 0. Defaults to True.
            show_step (bool, optional): Call the pre_exec_process and
                post_exec_process triggers. Defaults to True.
            forward (bool | None): Forward displayed output to the kernel
                trigger. Defaults to the global capture setting.

        Returns:
            tuple[str, str]: The stdout and stderr. If stdout or stderr is not
                required, it will be "".

        Raises:
            RUShellExecutionError: If retcode !=0 and strict == True.

        """
        if forward is None:
            forward = capture_process_output_enabled()

        stdout_arg = _stdout_argument(stdout=stdout, forward=forward)
        stderr_arg = _stderr_argument(stderr=stderr, forward=forward)

        if show_step:
            call_ktrigger(IKernelTrigger.pre_exec_process, proc=self)
        with Popen(  # noqa: S602
            self.cmd,
            shell=True,
            cwd=str(self.cwd),
            stdin=None,
            stdout=stdout_arg,
            stderr=stderr_arg,
        ) as self.process:
            readers, stdout_forwarder, stderr_forwarder = (
                self._start_popen_readers(
                    stdout_arg=stdout_arg,
                    stderr_arg=stderr_arg,
                    stdout=stdout,
                    stderr=stderr,
                )
            )
            ret = self._wait_popen(readers)
            stdout_data = _capture_result(
                stdout_forwarder,
                capture=stdout,
            )
            stderr_data = _capture_result(
                stderr_forwarder,
                capture=stderr == _STDERR_CAPTURE,
            )
            raise_exc = ret != 0 and fail_on_error
            if show_step:
                call_ktrigger(
                    IKernelTrigger.post_exec_process,
                    proc=self,
                    retcode=ret,
                    raise_exc=raise_exc,
                )
            if raise_exc:
                raise RUShellExecutionError(
                    _("Shell execution error."),  # type: ignore[arg-type]
                    retcode=ret,
                )
            return stdout_data, stderr_data, ret

    def terminate(self) -> None:
        """Terminate the process."""
        if self._pty is not None and self._pty.owns_process:
            self._pty.terminate()
            self._pty.wait()
            return
        self.process.terminate()
        self.process.wait()

    def __repr__(self) -> str:
        """Return the string representation of the object.

        Returns:
            str: The string representation.

        """
        if self._tempfile:
            return f"Process({self.origin_cmd!r})"
        return f"Process({self.cmd!r})"


def is_valid_pid(pid: int) -> bool:
    """Check if a pid is valid.

    Args:
        pid (int): The pid to check.

    Returns:
        bool: True if the pid is valid, otherwise False.

    """
    if sys.platform != "cygwin":
        return psutil.pid_exists(pid)

    # Cygwin/MSYS2 environment.
    return _cygwin_is_valid_pid(pid)


def _cygwin_is_valid_pid(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        pass
    return True
