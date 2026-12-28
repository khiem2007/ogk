"""Caching discovery must not reuse a digest for a new process or changed file."""
from dataclasses import replace
import hashlib
import os
import pytest
from agent.windows.process_rules import ProcessHashCache,ProcessIdentity


def test_repeated_scan_reuses_digest_but_new_process_identity_rehashes(tmp_path):
    path=tmp_path/'game.exe'
    path.write_bytes(b'benign image')
    calls=[]
    def hasher(path):
        calls.append(path)
        return hashlib.sha256(path.read_bytes()).hexdigest()
    cache=ProcessHashCache(hasher=hasher)
    process=ProcessIdentity(123,2,'child',str(path),None,10.)
    expected=cache.digest(process)
    assert cache.digest(process)==expected and len(calls)==1
    for changed in (replace(process,created_at=11.),replace(process,pid=124),
                    replace(process,sid='parent'),replace(process,session_id=3)):
        assert cache.digest(changed)==expected
    assert len(calls)==5


def test_changed_image_and_ttl_require_fresh_bytes_even_with_same_pid(tmp_path):
    path=tmp_path/'renamed.exe'
    path.write_bytes(b'first image')
    clock=[0.]
    cache=ProcessHashCache(monotonic=lambda:clock[0])
    process=ProcessIdentity(123,2,'child',str(path),None,10.)
    before=cache.digest(process)
    previous=path.stat()
    path.write_bytes(b'other image')
    os.utime(path,ns=(previous.st_atime_ns,previous.st_mtime_ns+1000000))
    assert cache.digest(process)!=before and cache.reads==2
    clock[0]=5
    cache.digest(process)
    assert cache.reads==3
    clock[0]=0  # A backward source cannot keep a cache entry alive indefinitely.
    cache.digest(process)
    assert cache.reads==4


def test_mutation_during_hash_is_not_cached_and_entries_are_bounded(tmp_path):
    path=tmp_path/'game.exe'
    path.write_bytes(b'initial')
    def racing(path):
        path.write_bytes(b'image replaced during read')
        return 'a'*64
    cache=ProcessHashCache(hasher=racing)
    process=ProcessIdentity(123,2,'child',str(path),None,10.)
    with pytest.raises(OSError,match='changed during'):
        cache.digest(process)
    assert not cache.entries
    cache=ProcessHashCache(max_entries=2)
    for pid in (1,2,3): cache.digest(replace(process,pid=pid))
    assert len(cache.entries)==2
    cache.clear()
    assert not cache.entries
