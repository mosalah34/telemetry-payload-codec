"""Pack and unpack scaled integer telemetry records.

A payload is a fixed sequence of fields, each one an integer with a scale and an
offset, packed little-endian. That is small enough for a LoRa frame, simple
enough to reproduce in C, and it keeps the float arithmetic on the edge where it
belongs.

Pure Python, no dependencies.
"""

from .codec import Field, Record, RecordError

__all__ = ["Field", "Record", "RecordError"]

__version__ = "0.1.0"
