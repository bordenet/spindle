from pathlib import Path

import pytest

from leveldb_writer import log_file, table_file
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
