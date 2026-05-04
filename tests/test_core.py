import pytest

from http_range_kit import (
    ByteRangeSpec,
    InvalidRangeHeader,
    UnsatisfiableRange,
    build_content_range,
    parse_range_header,
    resolve_byte_ranges,
)


def test_parse_single_closed_range():
    assert parse_range_header("bytes=0-499") == [ByteRangeSpec(start=0, end=499)]


def test_parse_open_ended_range():
    assert parse_range_header("bytes=500-") == [ByteRangeSpec(start=500, end=None)]


def test_parse_suffix_range():
    assert parse_range_header("bytes=-500") == [ByteRangeSpec(suffix_length=500)]


def test_parse_multiple_ranges_with_spaces():
    assert parse_range_header("bytes=0-99, 200-299, -50") == [
        ByteRangeSpec(start=0, end=99),
        ByteRangeSpec(start=200, end=299),
        ByteRangeSpec(suffix_length=50),
    ]


@pytest.mark.parametrize(
    "header",
    [
        "",
        "items=0-1",
        "bytes=",
        "bytes=-0",
        "bytes=-",
        "bytes=5-1",
        "bytes=a-1",
        "bytes=1-b",
        "bytes=1-2,",
    ],
)
def test_invalid_headers(header):
    with pytest.raises(InvalidRangeHeader):
        parse_range_header(header)


def test_resolve_closed_range():
    result = resolve_byte_ranges("bytes=0-99", size=1000)
    assert [(r.start, r.end, r.length) for r in result] == [(0, 99, 100)]
    assert result[0].content_range == "bytes 0-99/1000"


def test_resolve_open_ended_range_truncates_to_size():
    result = resolve_byte_ranges("bytes=900-1200", size=1000)
    assert [(r.start, r.end) for r in result] == [(900, 999)]


def test_resolve_suffix_range():
    result = resolve_byte_ranges("bytes=-50", size=200)
    assert [(r.start, r.end) for r in result] == [(150, 199)]


def test_resolve_ignores_unsatisfiable_members_but_keeps_satisfiable_ones():
    result = resolve_byte_ranges("bytes=999-1200, 2000-3000, -10", size=1000)
    assert [(r.start, r.end) for r in result] == [(999, 999), (990, 999)]


def test_resolve_raises_when_nothing_satisfiable():
    with pytest.raises(UnsatisfiableRange):
        resolve_byte_ranges("bytes=1000-1200", size=1000)


def test_resolve_zero_size_resource_is_unsatisfiable():
    with pytest.raises(UnsatisfiableRange):
        resolve_byte_ranges("bytes=0-10", size=0)


def test_build_content_range_validation():
    assert build_content_range(0, 9, 10) == "bytes 0-9/10"
    with pytest.raises(ValueError):
        build_content_range(10, 9, 10)
    with pytest.raises(ValueError):
        build_content_range(0, 10, 10)
