"""Minimal read-only LevelDB reader, standard library only.

Reads write-ahead logs and sorted tables directly, without taking the lock or
replaying the manifest. For each key the entry with the highest sequence number
wins and a deletion removes the key. Checksums are not verified. Blocks may be
uncompressed or Snappy compressed.
"""

from __future__ import annotations

import struct
from collections.abc import Iterator
from pathlib import Path

Entry = tuple[bytes, int, bytes | None]

_LOG_BLOCK = 32768
_LOG_HEADER = 7
_FOOTER = 48
_TABLE_MAGIC = bytes.fromhex("57fb808b247547db")
_DELETION = 0
_VALUE = 1
_ZERO, _FULL, _FIRST, _MIDDLE, _LAST = 0, 1, 2, 3, 4


class CorruptStore(ValueError):
    """A file that does not decode as LevelDB."""


def _varint(data: bytes, pos: int) -> tuple[int, int]:
    result = shift = 0
    while True:
        if pos >= len(data) or shift > 63:
            raise CorruptStore("bad varint")
        byte = data[pos]
        pos += 1
        result |= (byte & 0x7F) << shift
        if byte < 0x80:
            return result, pos
        shift += 7


def _take(data: bytes, pos: int, size: int) -> tuple[bytes, int]:
    end = pos + size
    if end > len(data):
        raise CorruptStore("truncated entry")
    return data[pos:end], end


def snappy_decompress(data: bytes) -> bytes:
    expected, pos = _varint(data, 0)
    out = bytearray()
    while pos < len(data):
        tag = data[pos]
        pos += 1
        kind = tag & 3
        if kind == 0:
            length = tag >> 2
            if length >= 60:
                raw, pos = _take(data, pos, length - 59)
                length = int.from_bytes(raw, "little")
            literal, pos = _take(data, pos, length + 1)
            out += literal
            continue
        if kind == 1:
            length = 4 + ((tag >> 2) & 7)
            raw, pos = _take(data, pos, 1)
            offset = ((tag >> 5) << 8) | raw[0]
        else:
            length = 1 + (tag >> 2)
            raw, pos = _take(data, pos, 2 if kind == 2 else 4)
            offset = int.from_bytes(raw, "little")
        start = len(out) - offset
        if offset == 0 or start < 0:
            raise CorruptStore("bad snappy copy")
        if offset >= length:
            out += out[start : start + length]
        else:
            for index in range(length):
                out.append(out[start + index])
    if len(out) != expected:
        raise CorruptStore("bad snappy length")
    return bytes(out)


def _log_records(data: bytes) -> Iterator[bytes]:
    pos = 0
    pending: bytearray | None = None
    while pos + _LOG_HEADER <= len(data):
        left = _LOG_BLOCK - pos % _LOG_BLOCK
        if left < _LOG_HEADER:
            pos += left
            continue
        length, kind = struct.unpack_from("<HB", data, pos + 4)
        if kind == _ZERO and length == 0:
            pos += left  # preallocated space
            continue
        if kind not in (_FULL, _FIRST, _MIDDLE, _LAST) or length > left - _LOG_HEADER:
            raise CorruptStore("bad log record header")
        pos += _LOG_HEADER
        if pos + length > len(data):
            return  # a record still being written
        fragment = data[pos : pos + length]
        pos += length
        if kind == _FULL:
            yield fragment
            pending = None
        elif kind == _FIRST:
            pending = bytearray(fragment)
        elif kind in (_MIDDLE, _LAST) and pending is not None:
            pending += fragment
            if kind == _LAST:
                yield bytes(pending)
                pending = None


def _log_entries(data: bytes) -> Iterator[Entry]:
    for record in _log_records(data):
        if len(record) < 12:
            raise CorruptStore("short write batch")
        sequence, count = struct.unpack_from("<QI", record, 0)
        pos = 12
        for index in range(count):
            raw, pos = _take(record, pos, 1)
            size, pos = _varint(record, pos)
            key, pos = _take(record, pos, size)
            value: bytes | None = None
            if raw[0] == _VALUE:
                size, pos = _varint(record, pos)
                value, pos = _take(record, pos, size)
            elif raw[0] != _DELETION:
                raise CorruptStore("unknown write type")
            yield key, sequence + index, value


def _block(data: bytes, offset: int, size: int) -> Iterator[tuple[bytes, bytes]]:
    raw, end = _take(data, offset, size)
    kind, _ = _take(data, end, 1)
    if kind[0] == 1:
        raw = snappy_decompress(raw)
    elif kind[0] != 0:
        raise CorruptStore(f"unsupported block compression {kind[0]}")
    if len(raw) < 4:
        raise CorruptStore("short block")
    restarts = struct.unpack_from("<I", raw, len(raw) - 4)[0]
    limit = len(raw) - 4 - 4 * restarts
    if limit < 0:
        raise CorruptStore("bad restart count")
    pos = 0
    key = b""
    while pos < limit:
        shared, pos = _varint(raw, pos)
        unshared, pos = _varint(raw, pos)
        value_size, pos = _varint(raw, pos)
        suffix, pos = _take(raw, pos, unshared)
        if shared > len(key):
            raise CorruptStore("bad shared key length")
        key = key[:shared] + suffix
        value, pos = _take(raw, pos, value_size)
        yield key, value


def _handle(data: bytes, pos: int) -> tuple[int, int, int]:
    offset, pos = _varint(data, pos)
    size, pos = _varint(data, pos)
    return offset, size, pos


def _table_entries(data: bytes) -> Iterator[Entry]:
    footer = data[-_FOOTER:]
    if len(footer) != _FOOTER or footer[-8:] != _TABLE_MAGIC:
        raise CorruptStore("not a table file")
    _, _, pos = _handle(footer, 0)  # metaindex
    index_offset, index_size, _ = _handle(footer, pos)
    for _, encoded in _block(data, index_offset, index_size):
        offset, size, _ = _handle(encoded, 0)
        for internal, value in _block(data, offset, size):
            if len(internal) < 8:
                raise CorruptStore("short internal key")
            trailer = int.from_bytes(internal[-8:], "little")
            yield internal[:-8], trailer >> 8, value if trailer & 0xFF == _VALUE else None


def read_store(directory: Path, prefix: bytes) -> tuple[dict[bytes, bytes], list[str]]:
    """Return live values for keys starting with *prefix*, and per-file problems.

    Entries decoded before a problem in a file are kept.
    """
    latest: dict[bytes, tuple[int, bytes | None]] = {}
    problems: list[str] = []
    try:
        paths = sorted(directory.iterdir())
    except OSError as error:
        return {}, [error.strerror or str(error)]
    for path in paths:
        if path.suffix == ".log":
            reader = _log_entries
        elif path.suffix in (".ldb", ".sst"):
            reader = _table_entries
        else:
            continue
        try:
            for key, sequence, value in reader(path.read_bytes()):
                if key.startswith(prefix) and (key not in latest or sequence > latest[key][0]):
                    latest[key] = (sequence, value)
        except (OSError, CorruptStore) as error:
            problems.append(f"{path.name}: {error}")
    return {key: value for key, (_, value) in latest.items() if value is not None}, problems
