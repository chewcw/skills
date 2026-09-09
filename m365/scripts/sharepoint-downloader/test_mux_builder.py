"""Task 7: mux builder tests (TDD)."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))


def make_box(box_type, payload):
    return struct.pack(">I", 8 + len(payload)) + box_type + payload


def test_mux_exists():
    from mux_builder import mux

    assert callable(mux)


def test_find_box():
    from mux_builder import find_box

    ftyp = make_box(b"ftyp", b"isom")
    moov = make_box(b"moov", make_box(b"mvhd", b"\x00" * 100))
    blob = ftyp + moov
    assert find_box(blob, b"ftyp") == ftyp
    assert find_box(blob, b"moov") == moov
    assert find_box(blob, b"free") is None


def test_read_write_u32():
    from mux_builder import read_u32, write_u32

    b = write_u32(123456)
    assert read_u32(b, 0) == 123456
    assert len(b) == 4


def test_build_stts():
    from mux_builder import build_stts

    # 3 samples, all 1000 ticks
    box = build_stts([(1000, 3)])
    assert box[4:8] == b"stts"
    entry_count = struct.unpack(">I", box[8:12])[0]
    assert entry_count == 1
    sample_count, delta = struct.unpack(">II", box[12:20])
    assert sample_count == 3 and delta == 1000


def test_build_stsz():
    from mux_builder import build_stsz

    box = build_stsz([24, 48, 72])
    assert box[4:8] == b"stsz"
    sample_size = struct.unpack(">I", box[12:16])[0]
    sample_count = struct.unpack(">I", box[16:20])[0]
    assert sample_size == 0 and sample_count == 3


def test_build_stco():
    from mux_builder import build_stco

    box = build_stco([40, 120])
    assert box[4:8] == b"stco"
    entry_count = struct.unpack(">I", box[8:12])[0]
    assert entry_count == 2
    off1, off2 = struct.unpack(">II", box[12:20])
    assert (off1, off2) == (40, 120)


def test_build_stss():
    from mux_builder import build_stss

    box = build_stss([1, 3])
    assert box[4:8] == b"stss"
    entry_count = struct.unpack(">I", box[8:12])[0]
    assert entry_count == 2
    entries = struct.unpack(">II", box[12:20])
    assert entries == (1, 3)


def test_mux_minimal_two_tracks():
    """Mux two minimal tracks' worth of metadata + sample data into a flat MP4."""
    from mux_builder import mux

    # Minimal fake fMP4 init segment: ftyp + moov with a trak
    ftyp = make_box(b"ftyp", b"isom")
    trak_payload = make_box(b"tkhd", b"\x00" * 84) + make_box(b"mdia", b"\x00" * 20)
    moov = make_box(b"moov", make_box(b"mvhd", b"\x00" * 100) + trak_payload)
    video_init = ftyp + moov

    # Audio init (no ftyp)
    audio_init = make_box(b"moov", make_box(b"mvhd", b"\x00" * 100) + trak_payload)

    out = mux(video_init, audio_init)
    assert out[:4 + 3] == out[:7]  # starts with ftyp box
    assert out[4:8] == b"ftyp"
    # Should contain a moov and mdat
    from mux_builder import find_box

    assert find_box(out, b"moov") is not None
    assert find_box(out, b"mdat") is not None
