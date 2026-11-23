"""Aware UTC datetimes for tests."""

from datetime import datetime, timezone


def utc(year, month, day, hour=0, minute=0):
    return datetime(year, month, day, hour, minute, tzinfo=timezone.utc)


NOW = utc(2026, 11, 23, 7, 0)
