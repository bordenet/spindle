"""Just enough of a LevelDB writer to build synthetic stores."""

from __future__ import annotations

import struct

_BLOCK = 32768

Write = tuple[int, bytes, bytes | None]


def varint(value: int) -> bytes:
    out = bytearray()
    while value >= 0x80:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    out.append(value)
    return bytes(out)


def _batch(writes: list[Write]) -> bytes:
    batch = bytearray(struct.pack("<QI", writes[0][0], len(writes)))
    for _, key, value in writes:
        batch += bytes([0 if value is None else 1]) + varint(len(key)) + key
        if value is not None:
            batch += varint(len(value)) + value
    return bytes(batch)


def _frame(out: bytearray, batch: bytes) -> None:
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
            return


def log_file(writes: list[Write]) -> bytes:
    """One write batch per (sequence, key, value); ``None`` deletes."""
    out = bytearray()
    for write in writes:
        _frame(out, _batch([write]))
    return bytes(out)


def log_batch(writes: list[Write]) -> bytes:
    """All writes in one batch, numbered from the first one's sequence."""
    out = bytearray()
    _frame(out, _batch(writes))
    return bytes(out)


def snappy_literal(data: bytes) -> bytes:
    """Snappy stream holding *data* as one literal with a two-byte length."""
    return varint(len(data)) + bytes([61 << 2]) + (len(data) - 1).to_bytes(2, "little") + data


def _block(entries: list[tuple[bytes, bytes]]) -> bytes:
    """Entries with shared key prefixes and a single restart point."""
    body = bytearray()
    previous = b""
    for key, value in entries:
        shared = 0
        while shared < min(len(key), len(previous)) and key[shared] == previous[shared]:
            shared += 1
        body += varint(shared) + varint(len(key) - shared) + varint(len(value))
        body += key[shared:] + value
        previous = key
    return bytes(body) + struct.pack("<II", 0, 1)


def table_file(writes: list[Write], *, compress: bool, per_block: int = 100) -> bytes:
    """A sorted table; writes must be in key order and ``None`` is a tombstone."""
    internal = [
        (key + ((seq << 8) | (value is not None)).to_bytes(8, "little"), value or b"")
        for seq, key, value in writes
    ]
    out = bytearray()

    def append(raw: bytes, *, squeeze: bool) -> bytes:
        stored = snappy_literal(raw) if squeeze else raw
        handle = varint(len(out)) + varint(len(stored))
        out.extend(stored + bytes([1 if squeeze else 0]) + b"\0\0\0\0")
        return handle

    index_entries: list[tuple[bytes, bytes]] = []
    for start in range(0, len(internal), per_block):
        chunk = internal[start : start + per_block]
        index_entries.append((chunk[-1][0], append(_block(chunk), squeeze=compress)))
    meta = append(_block([]), squeeze=False)
    index = append(_block(index_entries), squeeze=False)
    footer = (meta + index).ljust(40, b"\0") + bytes.fromhex("57fb808b247547db")
    return bytes(out) + footer
