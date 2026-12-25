"""Opt-in bounded timing diagnostics; never record IPC bodies or credentials."""
from __future__ import annotations

import logging
import os
import time
import threading
from contextlib import contextmanager


@contextmanager
def timed(stage, **fields):
    """Log slow operations, or every operation during a short lab trace."""
    start = time.monotonic()
    error='none'
    try:
        yield
    except BaseException as exc:
        error=type(exc).__name__
        raise
    finally:
        elapsed = time.monotonic() - start
        if elapsed >= .5 or error!='none' or os.environ.get('OGK_TIMING_TRACE') == '1':
            logging.warning('timing stage=%s pid=%d thread=%s elapsed_ms=%.3f error=%s %s', stage,
                            os.getpid(), threading.current_thread().name, elapsed * 1000,error,
                            ' '.join(f'{key}={value}' for key, value in fields.items()))
