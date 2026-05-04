from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional


class InvalidRangeHeader(ValueError):
    """Raised when a Range header cannot be parsed."""


class UnsatisfiableRange(ValueError):
    """Raised when a Range header is valid but cannot be satisfied for a given size."""


@dataclass(frozen=True)
class ByteRangeSpec:
    """Represents a single range spec from a Range header.

    For normal ranges, ``start`` and ``end`` are inclusive byte indexes.
    For suffix ranges like ``bytes=-500``, ``suffix_length`` is set.
    """

    start: Optional[int] = None
    end: Optional[int] = None
    suffix_length: Optional[int] = None

    @property
    def is_suffix(self) -> bool:
        return self.suffix_length is not None


@dataclass(frozen=True)
class ResolvedByteRange:
    start: int
    end: int
    size: int

    @property
    def length(self) -> int:
        return self.end - self.start + 1

    @property
    def content_range(self) -> str:
        return build_content_range(self.start, self.end, self.size)


def parse_range_header(value: str) -> List[ByteRangeSpec]:
    """Parse an HTTP Range header value.

    Supports only the ``bytes`` unit.

    Examples:
        >>> parse_range_header("bytes=0-499")
        [ByteRangeSpec(start=0, end=499, suffix_length=None)]
        >>> parse_range_header("bytes=-500")
        [ByteRangeSpec(start=None, end=None, suffix_length=500)]
    """

    if not isinstance(value, str) or not value.strip():
        raise InvalidRangeHeader("Range header must be a non-empty string")

    value = value.strip()
    if "=" not in value:
        raise InvalidRangeHeader("Range header must contain '='")

    unit, raw_ranges = value.split("=", 1)
    if unit.strip().lower() != "bytes":
        raise InvalidRangeHeader("Only 'bytes' range unit is supported")
    if not raw_ranges.strip():
        raise InvalidRangeHeader("Range header must contain at least one range")

    parsed: List[ByteRangeSpec] = []
    for chunk in raw_ranges.split(","):
        part = chunk.strip()
        if not part:
            raise InvalidRangeHeader("Empty range segment is not allowed")
        if "-" not in part:
            raise InvalidRangeHeader(f"Invalid range segment: {part!r}")

        start_text, end_text = part.split("-", 1)
        start_text = start_text.strip()
        end_text = end_text.strip()

        if start_text == "":
            if end_text == "":
                raise InvalidRangeHeader("Range segment cannot be '-' only")
            suffix_length = _parse_non_negative_int(end_text, field="suffix length")
            if suffix_length <= 0:
                raise InvalidRangeHeader("Suffix length must be greater than zero")
            parsed.append(ByteRangeSpec(suffix_length=suffix_length))
            continue

        start = _parse_non_negative_int(start_text, field="range start")
        if end_text == "":
            parsed.append(ByteRangeSpec(start=start, end=None))
            continue

        end = _parse_non_negative_int(end_text, field="range end")
        if end < start:
            raise InvalidRangeHeader("Range end cannot be smaller than range start")
        parsed.append(ByteRangeSpec(start=start, end=end))

    return parsed


def resolve_byte_ranges(value: str, size: int) -> List[ResolvedByteRange]:
    """Resolve a Range header into concrete byte offsets for a known resource size.

    Returns only satisfiable ranges. Raises ``UnsatisfiableRange`` if none can be served.
    """

    if size < 0:
        raise ValueError("size must be >= 0")

    specs = parse_range_header(value)
    resolved: List[ResolvedByteRange] = []

    for spec in specs:
        if size == 0:
            continue

        if spec.is_suffix:
            assert spec.suffix_length is not None
            length = min(spec.suffix_length, size)
            start = size - length
            end = size - 1
        else:
            assert spec.start is not None
            start = spec.start
            if start >= size:
                continue
            end = size - 1 if spec.end is None else min(spec.end, size - 1)
            if end < start:
                continue

        resolved.append(ResolvedByteRange(start=start, end=end, size=size))

    if not resolved:
        raise UnsatisfiableRange("No satisfiable byte ranges for resource size")
    return resolved


def build_content_range(start: int, end: int, size: int) -> str:
    if start < 0 or end < 0 or size < 0:
        raise ValueError("start, end, and size must be >= 0")
    if end < start:
        raise ValueError("end must be >= start")
    if size and end >= size:
        raise ValueError("end must be < size")
    return f"bytes {start}-{end}/{size}"


def _parse_non_negative_int(text: str, *, field: str) -> int:
    if not text.isdigit():
        raise InvalidRangeHeader(f"Invalid {field}: {text!r}")
    return int(text)
