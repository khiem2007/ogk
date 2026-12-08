"""Terminate only an identified, non-system application in the child session."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from pathlib import Path

from agent.windows.process_rules import AppBlockRule, ProcessIdentity, matching_rule, sha256_file


class WindowsProcessExecutor:
    def __init__(self, child_sid: str, session_id: int, *, protected_pids: frozenset[int] = frozenset()) -> None:
        if os.name != "nt" or session_id <= 0 or not child_sid.startswith("S-1-5-21-"):
            raise ValueError("An explicit Windows child SID and interactive session are required")
        self.child_sid = child_sid
        self.session_id = session_id
        self.protected_pids = protected_pids | {os.getpid()}

    def terminate(self, expected: ProcessIdentity, rules: tuple[AppBlockRule, ...]) -> bool:
        import win32api
        import win32con
        import win32process
        import win32security
        import win32ts
        import win32event

        if matching_rule(expected, rules, child_sid=self.child_sid, child_session_id=self.session_id,
                         protected_pids=self.protected_pids) is None:
            return False
        # Keep this handle until termination so a recycled PID cannot redirect
        # the action to a different process after identity validation.
        handle = win32api.OpenProcess(0x1000 | win32con.PROCESS_TERMINATE | win32con.SYNCHRONIZE, False, expected.pid)
        try:
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            critical = wintypes.BOOL()
            kernel.IsProcessCritical.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)]
            if not kernel.IsProcessCritical(int(handle), ctypes.byref(critical)) or critical.value:
                return False
            size = wintypes.DWORD(32768)
            buffer = ctypes.create_unicode_buffer(size.value)
            kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
            if not kernel.QueryFullProcessImageNameW(int(handle), 0, buffer, ctypes.byref(size)):
                return False
            executable = Path(buffer.value).resolve()
            if executable.is_relative_to(Path(os.environ["SystemRoot"]).resolve()):
                return False
            token = win32security.OpenProcessToken(handle, win32con.TOKEN_QUERY)
            try:
                sid = win32security.ConvertSidToStringSid(win32security.GetTokenInformation(token, win32security.TokenUser)[0])
            finally:
                token.Close()
            created = win32process.GetProcessTimes(handle)["CreationTime"].timestamp()
            actual = ProcessIdentity(expected.pid, win32ts.ProcessIdToSessionId(expected.pid), sid,
                                     str(executable), sha256_file(executable), created)
            if (actual.session_id, actual.sid, actual.executable_path.casefold(), actual.created_at) != (
                expected.session_id, expected.sid, str(Path(expected.executable_path).resolve()).casefold(), expected.created_at
            ):
                return False
            if matching_rule(actual, rules, child_sid=self.child_sid, child_session_id=self.session_id,
                             protected_pids=self.protected_pids) is None:
                return False
            win32api.TerminateProcess(handle, 1)
            return win32event.WaitForSingleObject(handle, 5000) == win32con.WAIT_OBJECT_0
        finally:
            handle.Close()
