"""One mutex across processes, from the standard library only.

The lock is an OS lock on an open file: fcntl.flock on macOS and Linux, msvcrt.locking on Windows. The
operating system drops it when the process exits, so a hook that crashes inside the lock never leaves it
held. Critical sections are a few file operations long; callers never wait for a slot while holding it.
"""
import os
import time

if os.name == "nt":
    import msvcrt

    def _try_lock(fd):
        try:
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False

    def _unlock(fd):
        try:
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
else:
    import fcntl

    def _try_lock(fd):
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False

    def _unlock(fd):
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        except OSError:
            pass


class LockTimeout(Exception):
    """The mutex stayed busy for longer than the caller allowed."""


class FileLock:
    """`with FileLock(path):` holds the mutex for the block. Raises LockTimeout after `timeout` seconds."""

    def __init__(self, path, timeout=10.0, step=0.02):
        self.path, self.timeout, self.step = path, timeout, step
        self.fd = None

    def __enter__(self):
        fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
        if os.name == "nt" and os.fstat(fd).st_size == 0:
            os.write(fd, b"\0")  # msvcrt locks a byte range; give it a byte to lock
        deadline = time.monotonic() + self.timeout
        while not _try_lock(fd):
            if time.monotonic() > deadline:
                os.close(fd)
                raise LockTimeout(self.path)
            time.sleep(self.step)
        self.fd = fd
        return self

    def __exit__(self, *exc):
        _unlock(self.fd)
        os.close(self.fd)
        self.fd = None
        return False
