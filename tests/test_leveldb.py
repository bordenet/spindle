import struct
from pathlib import Path

import pytest

from leveldb_writer import log_batch, log_file, table_file
from spindle.adapters.leveldb import CorruptStore, read_store, snappy_decompress


@pytest.mark.parametrize("compress", [False, True])
def test_newest_sequence_wins_across_table_and_log(tmp_path: Path, compress: bool) -> None:
    (tmp_path / "000001.ldb").write_bytes(
        table_file([(1, b"k:a", b"old"), (2, b"k:b", b"gone")], compress=compress)
    )
    (tmp_path / "000002.log").write_bytes(
        log_file([(3, b"k:a", b"new"), (4, b"k:b", None), (5, b"other", b"x")])
    )
    assert read_store(tmp_path, b"k:") == ({b"k:a": b"new"}, [])


def test_log_record_spanning_blocks(tmp_path: Path) -> None:
    big = bytes(range(256)) * 300
    (tmp_path / "000001.log").write_bytes(log_file([(1, b"k:big", big), (2, b"k:after", b"y")]))
    assert read_store(tmp_path, b"k:")[0] == {b"k:big": big, b"k:after": b"y"}


def test_half_written_log_tail_keeps_earlier_entries(tmp_path: Path) -> None:
    data = log_file([(1, b"k:a", b"one"), (2, b"k:b", b"two")])
    (tmp_path / "000001.log").write_bytes(data[:-3])
    assert read_store(tmp_path, b"k:") == ({b"k:a": b"one"}, [])


def test_unreadable_table_is_reported(tmp_path: Path) -> None:
    (tmp_path / "000001.ldb").write_bytes(b"not a table")
    values, problems = read_store(tmp_path, b"k:")
    assert values == {}
    assert problems == ["000001.ldb: not a table file"]


def test_snappy_overlapping_copy() -> None:
    # length 8: literal "ab", then copy 6 bytes from 2 back
    stream = bytes([8, 1 << 2]) + b"ab" + bytes([((6 - 4) << 2) | 1, 2])
    assert snappy_decompress(stream) == b"abababab"


def test_snappy_rejects_bad_offset() -> None:
    with pytest.raises(CorruptStore):
        snappy_decompress(bytes([4, ((4 - 4) << 2) | 1, 9]))


def test_blocks_prefixes_and_tombstones(tmp_path: Path) -> None:
    (tmp_path / "000001.log").write_bytes(log_file([(1, b"k:gone", b"old")]))
    (tmp_path / "000002.ldb").write_bytes(
        table_file(
            [(5, b"k:aaa", b"1"), (6, b"k:aab", b"2"), (7, b"k:gone", None), (8, b"k:z", b"3")],
            compress=True,
            per_block=2,
        )
    )
    assert read_store(tmp_path, b"k:") == ({b"k:aaa": b"1", b"k:aab": b"2", b"k:z": b"3"}, [])


def test_batch_entries_take_successive_sequences(tmp_path: Path) -> None:
    (tmp_path / "000001.log").write_bytes(
        log_batch([(10, b"k:a", b"first"), (0, b"k:a", b"second"), (0, b"k:b", b"two")])
    )
    (tmp_path / "000002.log").write_bytes(log_file([(10, b"k:a", b"older")]))
    assert read_store(tmp_path, b"k:") == ({b"k:a": b"second", b"k:b": b"two"}, [])


@pytest.mark.parametrize("width", [2, 4])
def test_snappy_long_offset_copy(width: int) -> None:
    tag = ((4 - 1) << 2) | (2 if width == 2 else 3)
    stream = bytes([8, 3 << 2]) + b"abcd" + bytes([tag]) + (4).to_bytes(width, "little")
    assert snappy_decompress(stream) == b"abcdabcd"


@pytest.mark.parametrize(
    "data",
    [b"this is not a leveldb log at all", struct.pack("<IHB", 0, 0xFFFF, 1) + b"x" * 40],
)
def test_corrupt_log_is_reported(tmp_path: Path, data: bytes) -> None:
    (tmp_path / "000001.log").write_bytes(data)
    assert read_store(tmp_path, b"k:") == ({}, ["000001.log: bad log record header"])


def test_zero_filled_log_tail_is_quiet(tmp_path: Path) -> None:
    (tmp_path / "000001.log").write_bytes(log_file([(1, b"k:a", b"one")]) + b"\0" * 500)
    assert read_store(tmp_path, b"k:") == ({b"k:a": b"one"}, [])


def test_bad_restart_count_is_reported(tmp_path: Path) -> None:
    data = bytearray(table_file([(1, b"k:a", b"v")], compress=False))
    # The data block comes first; its last four bytes are the restart count.
    end = data.index(struct.pack("<II", 0, 1))
    data[end + 4 : end + 8] = struct.pack("<I", 0xFFFF)
    (tmp_path / "000001.ldb").write_bytes(bytes(data))
    assert read_store(tmp_path, b"k:") == ({}, ["000001.ldb: bad restart count"])


def test_unlistable_store_is_reported(tmp_path: Path) -> None:
    target = tmp_path / "augment-kv-store"
    target.write_text("a file, not a directory", encoding="utf-8")
    values, problems = read_store(target, b"k:")
    assert values == {}
    assert len(problems) == 1
