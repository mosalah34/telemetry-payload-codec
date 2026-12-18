import pytest

from telemetry_codec import Field, Record, RecordError


def record():
    return Record(
        "sample",
        [
            Field("temperature", 16, signed=True, scale=0.01, offset=-40.0),
            Field("humidity", 16, signed=False, scale=0.01),
        ],
    )


def test_field_limits_follow_bits_and_scale():
    field = Field("temperature", 16, signed=True, scale=0.01, offset=-40.0)
    assert field.min_raw == -32768
    assert field.max_raw == 32767
    assert field.min_value == pytest.approx(-32768 * 0.01 - 40.0)
    assert field.max_value == pytest.approx(32767 * 0.01 - 40.0)


def test_to_raw_rounds_to_the_nearest_step():
    field = Field("x", 8, scale=0.1)
    assert field.to_raw(0.0) == 0
    assert field.to_raw(0.05) == 1
    assert field.to_raw(0.04) == 0
    assert field.to_raw(1.0) == 10


def test_to_raw_refuses_values_that_do_not_fit():
    field = Field("x", 8, signed=True)
    with pytest.raises(RecordError):
        field.to_raw(128)
    with pytest.raises(RecordError):
        field.to_raw(-129)
    unsigned = Field("u", 8)
    with pytest.raises(RecordError):
        unsigned.to_raw(-1)


def test_size_and_field_lookup():
    rec = record()
    assert rec.size_bytes == 4
    assert [f.name for f in rec.fields] == ["temperature", "humidity"]
    assert rec.field("humidity").bits == 16
    with pytest.raises(KeyError):
        rec.field("pressure")


def test_encode_decode_round_trip():
    rec = record()
    payload = rec.encode({"temperature": 21.5, "humidity": 48.0})
    assert len(payload) == 4
    values = rec.decode(payload)
    assert values["temperature"] == pytest.approx(21.5, abs=0.005)
    assert values["humidity"] == pytest.approx(48.0, abs=0.005)


def test_negative_values_survive_the_round_trip():
    rec = record()
    payload = rec.encode({"temperature": -12.34, "humidity": 5.0})
    values = rec.decode(payload)
    assert values["temperature"] == pytest.approx(-12.34, abs=0.005)


def test_the_payload_layout_is_little_endian_and_in_declaration_order():
    rec = Record("two_bytes", [Field("a", 8), Field("b", 8)])
    assert rec.encode({"a": 0x12, "b": 0x34}) == b"\x12\x34"


def test_unknown_and_missing_fields_are_rejected():
    rec = record()
    with pytest.raises(KeyError):
        rec.encode({"temperature": 20.0, "humidity": 50.0, "pressure": 1013.0})
    with pytest.raises(KeyError) as info:
        rec.encode({"temperature": 20.0})
    assert "humidity" in str(info.value)


def test_a_wrong_length_payload_is_rejected():
    rec = record()
    with pytest.raises(RecordError):
        rec.decode(b"\x00")
    with pytest.raises(RecordError):
        rec.decode(b"\x00" * 5)


def test_out_of_range_values_are_refused_on_encode():
    rec = Record("small", [Field("x", 8)])
    with pytest.raises(RecordError):
        rec.encode({"x": 300.0})


def test_fields_must_add_up_to_whole_bytes():
    with pytest.raises(ValueError):
        Record("odd", [Field("a", 4)])


def test_field_validation():
    with pytest.raises(ValueError):
        Field("", 8)
    with pytest.raises(ValueError):
        Field("a", 0)
    with pytest.raises(ValueError):
        Field("a", 33)
    with pytest.raises(ValueError):
        Field("a", 1, signed=True)
    with pytest.raises(ValueError):
        Field("a", 8, scale=0.0)


def test_record_validation():
    with pytest.raises(ValueError):
        Record("", [Field("a", 8)])
    with pytest.raises(ValueError):
        Record("empty", [])
    with pytest.raises(ValueError):
        Record("dup", [Field("a", 8), Field("a", 8)])
    with pytest.raises(TypeError):
        Record("bad", ["a"])


def test_describe_lists_the_layout():
    text = record().describe()
    assert text.startswith("sample (4 bytes)")
    assert "temperature" in text
    assert "signed" in text
