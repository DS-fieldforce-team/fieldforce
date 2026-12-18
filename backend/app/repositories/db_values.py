"""Helpers that turn driver-specific column values into the types the models declare."""

from datetime import time, timedelta


def time_from_db(value: time | timedelta) -> time:
    """Return a MySQL TIME column as a `time`.

    The asyncmy driver returns TIME columns as `timedelta`, which Pydantic refuses for a `time`.
    """
    if isinstance(value, timedelta):
        seconds = int(value.total_seconds())
        return time(seconds // 3600, seconds % 3600 // 60, seconds % 60)
    return value
