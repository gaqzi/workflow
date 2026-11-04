"""Checked reads of ccli's JSON: a missing key or a wrong type is a Refusal."""

import re


class Refusal(Exception):
    """A reason to stop with exit 1; the message goes to stderr as is."""


def _lookup(obj, path):
    value = obj
    for key, index in re.findall(r"([^.\[\]]+)|\[(\d+)\]", path):
        if index:
            if not isinstance(value, list) or int(index) >= len(value):
                raise KeyError(path)
            value = value[int(index)]
        else:
            if not isinstance(value, dict) or key not in value:
                raise KeyError(path)
            value = value[key]
    return value


def _has_type(value, kind):
    if isinstance(value, bool) and bool not in _as_tuple(kind):
        return False
    return isinstance(value, kind)


def _as_tuple(kind):
    return kind if isinstance(kind, tuple) else (kind,)


def need(obj, path, kind, command):
    """The value at path, which must be of the given type."""
    try:
        value = _lookup(obj, path)
    except KeyError:
        raise Refusal(f"ccli {command} JSON lacks {path}") from None
    if not _has_type(value, kind):
        raise Refusal(f"ccli {command} JSON lacks {path}")
    return value


def opt(obj, path, kind, command):
    """A value ccli leaves out when empty: absent or null reads as ''."""
    try:
        value = _lookup(obj, path)
    except KeyError:
        return ""
    if value is None:
        return ""
    if not _has_type(value, kind):
        raise Refusal(f"ccli {command} JSON lacks {path}")
    return value
