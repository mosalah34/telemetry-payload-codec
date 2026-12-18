"""Fixed-layout telemetry records built from scaled integers.

Every field is stored as an integer ``raw`` where the real value is
``raw * scale + offset``. Encoding rounds to the nearest raw value and refuses a
value that does not fit, rather than wrapping it, because a wrapped temperature
reads as a plausible but wrong number at the other end.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List


class RecordError(Exception):
    """Raised for a value that does not fit the record."""


@dataclass(frozen=True)
class Field:
    """One value in the payload."""

    name: str
    bits: int
    signed: bool = False
    scale: float = 1.0
    offset: float = 0.0

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("field name must not be empty")
        if not 1 <= self.bits <= 32:
            raise ValueError("bits must be 1..32 for %s" % self.name)
        if self.signed and self.bits < 2:
            raise ValueError("a signed field needs at least 2 bits (%s)" % self.name)
        if self.scale <= 0:
            raise ValueError("scale must be > 0 for %s" % self.name)

    @property
    def min_raw(self) -> int:
        return -(1 << (self.bits - 1)) if self.signed else 0

    @property
    def max_raw(self) -> int:
        return (1 << (self.bits - 1)) - 1 if self.signed else (1 << self.bits) - 1

    @property
    def min_value(self) -> float:
        return self.min_raw * self.scale + self.offset

    @property
    def max_value(self) -> float:
        return self.max_raw * self.scale + self.offset

    def to_raw(self, value: float) -> int:
        scaled = (float(value) - self.offset) / self.scale
        raw = int(scaled + 0.5) if scaled >= 0 else -int(-scaled + 0.5)
        if raw < self.min_raw or raw > self.max_raw:
            raise RecordError(
                "%s: %r is outside %r..%r"
                % (self.name, value, self.min_value, self.max_value)
            )
        return raw

    def from_raw(self, raw: int) -> float:
        return raw * self.scale + self.offset


class Record:
    """A fixed set of fields packed in declaration order."""

    def __init__(self, name: str, fields: Iterable[Field]) -> None:
        if not name:
            raise ValueError("record name must not be empty")
        self.name = name
        self._fields: List[Field] = list(fields)
        if not self._fields:
            raise ValueError("a record needs at least one field")
        seen = set()
        for field in self._fields:
            if not isinstance(field, Field):
                raise TypeError("record entries must be Field instances")
            if field.name in seen:
                raise ValueError("duplicate field %r" % field.name)
            seen.add(field.name)
        if sum(field.bits for field in self._fields) % 8 != 0:
            raise ValueError(
                "fields must add up to whole bytes, got %d bits"
                % sum(field.bits for field in self._fields)
            )

    @property
    def fields(self) -> List[Field]:
        return list(self._fields)

    @property
    def size_bytes(self) -> int:
        return sum(field.bits for field in self._fields) // 8

    def field(self, name: str) -> Field:
        for field in self._fields:
            if field.name == name:
                return field
        raise KeyError("unknown field %r in %s" % (name, self.name))

    def encode(self, values: Dict[str, Any]) -> bytes:
        """Pack named values into the fixed layout."""
        known = set(field.name for field in self._fields)
        for key in values:
            if key not in known:
                raise KeyError(
                    "unknown field %r, known: %s" % (key, ", ".join(sorted(known)))
                )
        missing = [field.name for field in self._fields if field.name not in values]
        if missing:
            raise KeyError("missing field(s): %s" % ", ".join(missing))
        raw_values = [(field, field.to_raw(values[field.name])) for field in self._fields]
        total_bits = sum(field.bits for field, _ in raw_values)
        accumulator = 0
        position = 0
        for field, raw in raw_values:
            if raw < 0:
                raw += 1 << field.bits
            accumulator |= raw << position
            position += field.bits
        return accumulator.to_bytes(total_bits // 8, "little")

    def decode(self, payload: bytes) -> Dict[str, float]:
        """Unpack a payload into real values."""
        payload = bytes(payload)
        if len(payload) != self.size_bytes:
            raise RecordError(
                "%s needs %d bytes, got %d"
                % (self.name, self.size_bytes, len(payload))
            )
        accumulator = int.from_bytes(payload, "little")
        values: Dict[str, float] = {}
        position = 0
        for field in self._fields:
            mask = (1 << field.bits) - 1
            raw = (accumulator >> position) & mask
            if field.signed and raw & (1 << (field.bits - 1)):
                raw -= 1 << field.bits
            values[field.name] = field.from_raw(raw)
            position += field.bits
        return values

    def describe(self) -> str:
        lines = ["%s (%d bytes)" % (self.name, self.size_bytes)]
        for field in self._fields:
            kind = "signed" if field.signed else "unsigned"
            lines.append(
                "  %-12s %2d bits %-8s scale %-6g offset %-6g %g..%g"
                % (
                    field.name,
                    field.bits,
                    kind,
                    field.scale,
                    field.offset,
                    field.min_value,
                    field.max_value,
                )
            )
        return "\n".join(lines)
