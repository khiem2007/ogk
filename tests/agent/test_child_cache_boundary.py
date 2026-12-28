"""Deleting application data must never traverse a redirected user folder."""
from pathlib import Path
import os
import base64
import subprocess
import pytest
from agent.windows.runtime import child_cache_directory


def test_cache_target_is_the_named_application_directory(tmp_path):
    profile=tmp_path.resolve()
    assert child_cache_directory(profile)==profile/'AppData/Local/OpenGuardKidsB05'


def test_redirected_cache_is_rejected_without_deleting_user_data(tmp_path):
    profile=tmp_path.resolve()
    documents=profile/'Documents'
    documents.mkdir()
    important=documents/'keep.txt'
    important.write_text('User data')
    cache=profile/'AppData/Local/OpenGuardKidsB05'
    cache.parent.mkdir(parents=True)
    try:
        cache.symlink_to(documents,target_is_directory=True)
    except OSError as exc:
        if os.name!='nt':
            pytest.skip('Symbolic-link creation is unavailable: '+type(exc).__name__)
        # Standard Windows accounts can create directory junctions without the
        # developer-mode privilege required for symbolic links.
        quoted_cache=str(cache).replace("'","''")
        quoted_documents=str(documents).replace("'","''")
        script=f"New-Item -ItemType Junction -Path '{quoted_cache}' -Target '{quoted_documents}' -ErrorAction Stop | Out-Null"
        encoded=base64.b64encode(script.encode('utf-16-le')).decode('ascii')
        result=subprocess.run(['powershell.exe','-NoProfile','-EncodedCommand',encoded],capture_output=True,timeout=30)
        assert result.returncode==0,'Could not create the isolated NTFS junction fixture'
    with pytest.raises(ValueError,match='redirected'):
        child_cache_directory(profile)
    assert important.read_text()=='User data'
