"""Minimal executable identity allowed in usage events (never a path/title)."""
import re

EXECUTABLE_NAME_PATTERN = r'^[^<>:"/\\|?*\x00-\x1f\x7f]{1,251}\.(?:[eE][xX][eE]|[cC][oO][mM]|[sS][cC][rR])$'


def executable_basename(value: object) -> str:
    if not isinstance(value, str) or len(value) > 255 or not re.fullmatch(EXECUTABLE_NAME_PATTERN, value):
        raise ValueError("Executable must be a basename, without a path or private content")
    return value.casefold()
