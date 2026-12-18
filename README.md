# telemetry-payload-codec

Pack and unpack scaled integer telemetry records into a fixed byte layout, in pure Python.

A telemetry frame is a compromise: small enough for the radio, simple enough to
reproduce in C, and readable enough that a wrong value gets noticed. Sending
floats as text costs bytes; sending raw floats costs portability. The middle path
is what this package does: every value is an integer with a scale and an offset,
packed little-endian in a fixed layout.

No dependencies, Python 3.8+.

## What is in the box

| Module | Purpose |
| --- | --- |
| `telemetry_codec/codec.py` | `Field`, `Record`, `RecordError` |

## Quick start

```python
from telemetry_codec import Field, Record

sample = Record("sample", [
    Field("temperature", 16, signed=True, scale=0.01, offset=-40.0),
    Field("humidity", 16, scale=0.01),
])

payload = sample.encode({"temperature": 21.5, "humidity": 41.5})
print(payload.hex(" "))        # 06 18 36 10
print(sample.decode(payload))  # {'temperature': 21.5, 'humidity': 41.5}
print(sample.size_bytes)       # 4
```

## How a field works

`Field(name, bits, signed=False, scale=1.0, offset=0.0)` stores an integer `raw`
where the real value is `raw * scale + offset`.

- **Encoding** computes `round((value - offset) / scale)` and refuses a value
  outside the field's range instead of wrapping it. A wrapped temperature reads as
  a plausible but wrong number at the other end, which is worse than a rejected
  sample.
- **Decoding** reverses that, sign-extending a signed field.
- **The layout** is the declaration order, little-endian, and the fields have to
  add up to whole bytes: a record whose bits do not divide by 8 is refused at
  construction, so the size is always exact.

`describe()` prints the layout with each field's range, which is the thing to
paste into a protocol document.

## Example output

`python examples/demo.py`:

```
sample (9 bytes)
  temperature  16 bits signed   scale 0.01   offset -40    -367.68..287.67
  humidity     16 bits unsigned scale 0.01   offset 0      0..655.35
  pressure     32 bits unsigned scale 0.1    offset 0      0..4.29497e+08
  battery       8 bits unsigned scale 0.02   offset 0      0..5.1

Row 1
  values:  {battery: 3.92, humidity: 41.5, pressure: 1013.2, temperature: 21.5}
  payload: 06 18 36 10 94 27 00 00 c4  (9 bytes)
  decoded: {battery: 3.92, humidity: 41.5, pressure: 1013.2, temperature: 21.5}
  largest round-trip error: 0

Row 2
  values:  {battery: 3.6, humidity: 88, pressure: 998, temperature: -12.34}
  payload: ce 0a 60 22 fc 26 00 00 b4  (9 bytes)
  decoded: {battery: 3.6, humidity: 88, pressure: 998, temperature: -12.34}
  largest round-trip error: 0

Row 3
  values:  {battery: 0, humidity: 0, pressure: 0, temperature: 0}
  payload: a0 0f 00 00 00 00 00 00 00  (9 bytes)
  decoded: {battery: 0, humidity: 0, pressure: 0, temperature: 0}
  largest round-trip error: 0

The same four values as JSON text would be 76 bytes.

A value that does not fit is refused
  pressure: 500000000.0 is outside 0.0..429496729.5
```

The field choices are an example, not a real sensor's datasheet. The run is
deterministic: fixed values, no clock, no randomness.

## Tests

```
python -m pytest -q
```

The suite covers field limits from bits and scale, rounding to the nearest step,
refusing values that do not fit, size and field lookup, round trips including
negative values, the little-endian declaration order, unknown and missing fields,
wrong-length payloads, the whole-byte rule, and the declaration errors.

## Notes and limits

- Fixed layout only. There is no versioning, no optional fields, no varint and no
  compression; if a field is added, the size changes and both ends have to know.
- No checksum and no framing. Put a CRC and a header around this payload; this
  package only fills the body.
- Little-endian only, which matches the usual MCU and is what `int.from_bytes`
  does here. A big-endian peer needs its own encoder.
- Offsets and scales are floats in Python, so a scale like 0.1 is not exactly
  representable. The round-trip error stays within half a step, which is what the
  demo's error column shows, but this is not exact decimal arithmetic.
- Nothing here has been run on hardware, and no claims are made about payload
  timing or radio behaviour.

## Layout

```
telemetry_codec/     package
tests/               pytest suite
examples/demo.py     the run above
```
