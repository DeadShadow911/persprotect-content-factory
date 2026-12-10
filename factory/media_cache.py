"""Command-local immutable media cache. Never cache approvals or registry reads."""
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
import hashlib
import os
from pathlib import Path

MAX_IMAGE_BYTES=100*1024*1024
_active=ContextVar('media_cache',default=None)


@contextmanager
def scope():
    if _active.get() is not None:
        yield
        return
    token=_active.set({'paths':{},'hashes':{},'values':{}})
    try:yield
    finally:_active.reset(token)


def command(fn):
    @wraps(fn)
    def run(*args,**kwargs):
        with scope():return fn(*args,**kwargs)
    return run


def fingerprint(stat):
    return stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns


def revision(path):
    """Windows stat.ctime is creation time, not the file's change time.

    Query the filesystem change stamp so restoring mtime cannot hide a rewrite.
    If unavailable, omit path caching (SHA-based checks still remain cached).
    """
    if os.name!='nt':return 0  # POSIX ctime is already in fingerprint().
    import ctypes
    from ctypes import wintypes
    import msvcrt
    class BasicInfo(ctypes.Structure):
        _fields_=[('created',ctypes.c_longlong),('accessed',ctypes.c_longlong),
                  ('written',ctypes.c_longlong),('changed',ctypes.c_longlong),('attributes',wintypes.DWORD)]
    query=ctypes.WinDLL('kernel32',use_last_error=True).GetFileInformationByHandleEx
    query.argtypes=[wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD]
    query.restype=wintypes.BOOL
    with path.open('rb') as stream:
        info=BasicInfo()
        if not query(msvcrt.get_osfhandle(stream.fileno()),0,ctypes.byref(info),ctypes.sizeof(info)):return None
        return info.changed


def read(path,limit=None):
    path=Path(path).resolve()
    if limit is None and path.suffix.lower()=='.png':limit=MAX_IMAGE_BYTES
    before=path.stat()
    if limit is not None and before.st_size>limit:raise ValueError('image file size exceeds limit')
    cache=_active.get()
    stamp=revision(path) if cache is not None else None
    key=(str(path),fingerprint(before),stamp)
    if stamp is None:cache=None
    if cache is not None and key in cache['paths']:return cache['paths'][key]
    with path.open('rb') as stream:
        data=stream.read() if limit is None else stream.read(limit+1)
        after=os.fstat(stream.fileno())
    if limit is not None and len(data)>limit:raise ValueError('image file size exceeds limit')
    if (fingerprint(before)!=fingerprint(after) or fingerprint(path.stat())!=fingerprint(after) or
            cache is not None and stamp!=revision(path)):
        raise ValueError('media changed while reading')
    if cache is not None:cache['paths'][key]=data
    return data


def digest_bytes(data):
    cache=_active.get()
    if cache is None:return hashlib.sha256(data).hexdigest()
    if data not in cache['hashes']:cache['hashes'][data]=hashlib.sha256(data).hexdigest()
    return cache['hashes'][data]


def sha(path):return digest_bytes(read(path))


def remember(kind,key,calculate):
    cache=_active.get()
    if cache is None:return calculate()
    cache=cache['values'];key=(kind,key)
    if key not in cache:cache[key]=calculate()
    return cache[key]
