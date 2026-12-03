"""Just enough of a LevelDB writer to build synthetic stores."""

from __future__ import annotations

import struct

_BLOCK = 32768


def varint(value: int) -> bytes:
    out = bytearray()
    while value >= 0x80:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    out.append(value)
    return bytes(out)


def log_file(writes: list[tuple[int, bytes, bytes | None]]) -> bytes:
    """One write batch per (sequence, key, value); ``None`` deletes."""
    out = bytearray()
    for sequence, key, value in writes:
        batch = struct.pack("<QI", sequence, 1)
        batch += bytes([0 if value is None else 1]) + varint(len(key)) + key
        if value is not None:
            batch += varint(len(value)) + value
        first = True
        while True:
            left = _BLOCK - len(out) % _BLOCK
            if left < 7:
                out += b"\0" * left
                continue
            fragment, batch = batch[: left - 7], batch[left - 7 :]
            if first:
                kind = 2 if batch else 1
            else:
                kind = 3 if batch else 4
            out += struct.pack("<IHB", 0, len(fragment), kind) + fragment
            first = False
            if not batch:
                break
    return bytes(out)


def snappy_literal(data: bytes) -> bytes:
    """Snappy stream holding *data* as one literal with a two-byte length."""
    return varint(len(data)) + bytes([61 << 2]) + (len(data) - 1).to_bytes(2, "little") + data


def _block(entries: list[tuple[bytes, bytes]]) -> bytes:
    body = bytearray()
    for key, value in entries:
        body += varint(0) + varint(len(key)) + varint(len(value)) + key + value
    return bytes(body) + struct.pack("<II", 0, 1)


def table_file(writes: list[tuple[int, bytes, bytes]], *, compress: bool) -> bytes:
    internal = [(key + ((seq << 8) | 1).to_bytes(8, "little"), value) for seq, key, value in writes]
    out = bytearray()

    def append(raw: bytes, *, squeeze: bool) -> bytes:
        stored = snappy_literal(raw) if squeeze else raw
        handle = varint(len(out)) + varint(len(stored))
        out.extend(stored + bytes([1 if squeeze else 0]) + b"\0\0\0\0")
        return handle

    data = append(_block(internal), squeeze=compress)
    meta = append(_block([]), squeeze=False)
    index = append(_block([(internal[-1][0], data)]), squeeze=False)
    footer = (meta + index).ljust(40, b"\0") + bytes.fromhex("57fb808b247547db")
    return bytes(out) + footer
