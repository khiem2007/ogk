"""Opt-in enforcement check. Run only as Child in the disposable Windows VM."""
from dataclasses import replace
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import psutil
import win32api
import win32process
import win32security
import win32ts

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent.windows.process_executor import WindowsProcessExecutor
from agent.windows.process_rules import AppBlockRule, ProcessIdentity, sha256_file


def main():
    if sys.argv[1:] != ["--execute-lab"]:
        raise SystemExit("Pass --execute-lab inside the disposable Child VM")
    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), 8)
    try:
        sid = win32security.ConvertSidToStringSid(win32security.GetTokenInformation(token, win32security.TokenUser)[0])
    finally:
        token.Close()
    session = win32ts.ProcessIdToSessionId(os.getpid())
    directory = tempfile.TemporaryDirectory(prefix="ogk-process-lab-")
    demo = Path(directory.name) / "ogk-renamed-demo.exe"
    shutil.copy2(sys.executable, demo)
    for dependency in ("python313.dll", "python3.dll", "python313.zip", "python313._pth"):
        shutil.copy2(Path(sys.executable).with_name(dependency), Path(directory.name) / dependency)
    for dependency in Path(sys.executable).parent.glob("vcruntime*.dll"):
        shutil.copy2(dependency, Path(directory.name) / dependency.name)
    process = subprocess.Popen([str(demo), "-c", "import time; time.sleep(120)"])
    try:
        handle = win32api.OpenProcess(0x1000, False, process.pid)
        try:
            created = win32process.GetProcessTimes(handle)["CreationTime"].timestamp()
        finally:
            handle.Close()
        identity = ProcessIdentity(process.pid, session, sid, str(demo), sha256_file(demo), created)
        executor = WindowsProcessExecutor(sid, session)
        rules = (AppBlockRule("hash-demo", "original-name.exe", identity.executable_sha256),)
        assert not executor.terminate(replace(identity, sid="S-1-5-18"), rules)
        assert not executor.terminate(replace(identity, session_id=session + 1), rules)
        assert not executor.terminate(replace(identity, created_at=created - 1), rules)
        assert psutil.pid_exists(process.pid)
        assert executor.terminate(identity, rules)
        print(json.dumps({"wrong_sid_rejected": True, "wrong_session_rejected": True,
                          "creation_mismatch_rejected": True, "renamed_hash_demo_terminated": True}))
    finally:
        if process.poll() is None:
            process.terminate()
        process.wait(timeout=5)
        demo.unlink()
        directory.cleanup()


if __name__ == "__main__":
    main()
