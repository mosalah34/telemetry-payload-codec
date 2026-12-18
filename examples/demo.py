"""Encode and decode a made-up telemetry record.

The field choices are an example, not a real sensor's datasheet.

Run with:  python examples/demo.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from telemetry_codec import Field, Record, RecordError

SAMPLE = Record(
    "sample",
    [
        Field("temperature", 16, signed=True, scale=0.01, offset=-40.0),
        Field("humidity", 16, scale=0.01),
        Field("pressure", 32, scale=0.1),
        Field("battery", 8, scale=0.02),
    ],
)

ROWS = [
    {"temperature": 21.5, "humidity": 41.5, "pressure": 1013.2, "battery": 3.92},
    {"temperature": -12.34, "humidity": 88.0, "pressure": 998.0, "battery": 3.6},
    {"temperature": 0.0, "humidity": 0.0, "pressure": 0.0, "battery": 0.0},
]


def show(values):
    return "{" + ", ".join("%s: %g" % (k, values[k]) for k in sorted(values)) + "}"


def main():
    print(SAMPLE.describe())
    print()

    for index, row in enumerate(ROWS, start=1):
        payload = SAMPLE.encode(row)
        decoded = SAMPLE.decode(payload)
        print("Row %d" % index)
        print("  values:  %s" % show(row))
        print("  payload: %s  (%d bytes)" % (" ".join("%02x" % b for b in payload), len(payload)))
        print("  decoded: %s" % show(decoded))
        worst = max(abs(decoded[name] - row[name]) for name in row)
        print("  largest round-trip error: %g" % worst)
        print()

    print(
        "The same four values as JSON text would be %d bytes."
        % len('{"battery": 3.92, "humidity": 41.5, "pressure": 1013.2, "temperature": 21.5}')
    )
    print()

    print("A value that does not fit is refused")
    try:
        SAMPLE.encode(
            {"temperature": 21.5, "humidity": 41.5, "pressure": 5e8, "battery": 3.92}
        )
    except RecordError as error:
        print("  %s" % error)


if __name__ == "__main__":
    main()
