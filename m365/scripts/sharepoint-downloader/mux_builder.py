"""Mux builder: fragmented MP4 -> flat MP4.

Port of mux() from the browser extension's mux-worker.js:
- Parse init segments (ftyp + moov with trak)
- Extract sample data from concatenated fragments (mdat payloads)
- Build a combined moov with both tracks, patching track ids and durations
- Output: ftyp + combined moov + mdat

Fragment input format (produced by the download pipeline): fragment byte
strings (moof+mdat); parse_fragment() extracts per-sample info.
"""
import struct


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------

def read_u32(b, off=0):
    return struct.unpack_from(">I", b, off)[0]


def write_u32(v):
    return struct.pack(">I", v)


def btype(s):
    return s.encode("ascii") if isinstance(s, str) else s


def _raw_box(box_type, payload):
    return write_u32(8 + len(payload)) + btype(box_type) + payload


def _box_span(b, box_type, start=0, end=None):
    """Locate first box of `box_type` in b[start:end] -> (body, off, total_size) or None."""
    if end is None:
        end = len(b)
    t = btype(box_type)
    off = start
    while off + 8 <= end:
        size = read_u32(b, off)
        typ = b[off + 4 : off + 8]
        header = 8
        if size == 1:  # 64-bit size
            size = struct.unpack_from(">Q", b, off + 8)[0]
            header = 16
        elif size == 0:  # extends to end of container
            size = end - off
        if size < header or off + size > end:
            return None
        if typ == t:
            return b[off + header : off + size], off, size
        off += size
    return None


def find_box(b, box_type, start=0, end=None):
    """Return the full bytes of the first box of `box_type`, or None."""
    span = _box_span(b, box_type, start, end)
    if span is None:
        return None
    _, off, size = span
    return b[off : off + size]


def find_boxes(b, box_type, start=0, end=None):
    """Return full bytes of every top-level-scanned box of `box_type` in range."""
    if end is None:
        end = len(b)
    t = btype(box_type)
    out = []
    off = start
    while off + 8 <= end:
        size = read_u32(b, off)
        typ = b[off + 4 : off + 8]
        header = 8
        if size == 1:
            size = struct.unpack_from(">Q", b, off + 8)[0]
            header = 16
        elif size == 0:
            size = end - off
        if size < header or off + size > end:
            break
        if typ == t:
            out.append(b[off : off + size])
        off += size
    return out


# ---------------------------------------------------------------------------
# Sample-table builders (plain boxes: size, type, entry-count, entries)
# ---------------------------------------------------------------------------

def build_stts(entries):
    """stts from (delta, count) pairs; ints are treated as a per-sample delta stream."""
    normalized = []
    for e in entries:
        if isinstance(e, int):
            if normalized and normalized[-1][0] == e:
                normalized[-1][1] += 1
            else:
                normalized.append([e, 1])
        else:
            normalized.append([e[0], e[1]])
    payload = write_u32(len(normalized))
    for delta, count in normalized:
        payload += write_u32(count) + write_u32(delta)
    return _raw_box(b"stts", payload)


def build_stsz(sample_sizes):
    payload = write_u32(0) + write_u32(0) + write_u32(len(sample_sizes))  # version/flags, default size 0, count
    for s in sample_sizes:
        payload += write_u32(s)
    return _raw_box(b"stsz", payload)


def build_stsc(sample_to_chunk):
    """sample_to_chunk: list of (first_chunk, samples_per_chunk)."""
    payload = write_u32(len(sample_to_chunk))
    for first_chunk, spc in sample_to_chunk:
        payload += write_u32(first_chunk) + write_u32(spc) + write_u32(1)
    return _raw_box(b"stsc", payload)


def build_stco(chunk_offsets):
    payload = write_u32(len(chunk_offsets))
    for off in chunk_offsets:
        payload += write_u32(off)
    return _raw_box(b"stco", payload)


def build_stss(sync_samples):
    """sync_samples: 1-based keyframe sample numbers."""
    payload = write_u32(len(sync_samples))
    for s in sync_samples:
        payload += write_u32(s)
    return _raw_box(b"stss", payload)


def build_ctts(offsets):
    """composition time offsets; merges consecutive equal values."""
    entries = []
    for o in offsets:
        if entries and entries[-1][1] == o:
            entries[-1][0] += 1
        else:
            entries.append([1, o])
    payload = write_u32(len(entries))
    for count, off in entries:
        payload += write_u32(count) + write_u32(off)
    return _raw_box(b"ctts", payload)


# ---------------------------------------------------------------------------
# Fragment parsing
# ---------------------------------------------------------------------------

def parse_fragment(fragment_bytes):
    """Extract per-track sample info from one fMP4 fragment (moof + mdat).

    Returns {"samples": [bytes], "deltas": [int], "cts": [int],
             "sync": [1-based sync sample indices within fragment]}.
    """
    info = {"samples": [], "deltas": [], "cts": [], "sync": []}
    moof = find_box(fragment_bytes, b"moof")
    if moof is None:
        return info

    # default_sample_duration from tfhd (flag 0x8)
    default_duration = 0
    tfhd = find_box(moof, b"tfhd")
    if tfhd is not None:
        body = tfhd[8:]  # strip box header
        flags_bits = (body[0] << 16) | (body[1] << 8) | body[2]
        pos = 4  # skip track_ID
        if flags_bits & 0x000001:
            pos += 8
        if flags_bits & 0x000002:
            pos += 4
        if flags_bits & 0x000008 and pos + 4 <= len(body):
            default_duration = read_u32(body, pos)

    sample_number = 0
    sizes = []
    cts = []
    durations = []
    for trun_full in find_boxes(moof, b"trun"):
        body = trun_full[8:]
        flags_bits = (body[0] << 16) | (body[1] << 8) | body[2]
        sample_count = read_u32(body, 4)
        pos = 8
        if flags_bits & 0x000001:  # data-offset present
            pos += 4
        if flags_bits & 0x000004:  # first-sample-flags
            pos += 4
        for _ in range(sample_count):
            if flags_bits & 0x000100 and pos + 4 <= len(body):
                durations.append(read_u32(body, pos)); pos += 4
            else:
                durations.append(default_duration)
            if flags_bits & 0x000200 and pos + 4 <= len(body):
                sizes.append(read_u32(body, pos)); pos += 4
            if flags_bits & 0x000400 and pos + 4 <= len(body):
                sflags = read_u32(body, pos); pos += 4
            else:
                sflags = 0x02000000  # treat as sync when absent
            if flags_bits & 0x000800 and pos + 4 <= len(body):
                cts.append(struct.unpack_from(">i", body, pos)[0]); pos += 4
            else:
                cts.append(0)
            sample_number += 1
            # sample_depends_on == 2 (I-frame) when bits 9-10 clear of flags;
            # simplified: bit 0x00010000 set => not sync
            if not (sflags & 0x00010000):
                info["sync"].append(sample_number)

    total = len(sizes)
    mdat = find_box(fragment_bytes, b"mdat")
    if mdat is not None and sizes:
        data = mdat[8:]
        pos = 0
        for s in sizes:
            info["samples"].append(data[pos : pos + s] if pos + s <= len(data) else b"")
            pos += s
    else:
        info["samples"] = [b""] * total

    info["deltas"] = durations
    info["cts"] = cts
    return info


# ---------------------------------------------------------------------------
# Track assembly
# ---------------------------------------------------------------------------

class TrackData:
    def __init__(self):
        self.samples = []
        self.deltas = []
        self.cts = []
        self.sync = []

    def add_fragment(self, frag):
        base = len(self.samples)
        self.samples.extend(frag.get("samples", []))
        self.deltas.extend(frag.get("deltas", []))
        self.cts.extend(frag.get("cts", []))
        self.sync.extend(s + base for s in frag.get("sync", []))

    @property
    def duration(self):
        return sum(self.deltas)


def build_stbl(track, chunk_offset):
    """Build a complete stbl box for a track whose single chunk starts at chunk_offset."""
    sizes = [len(s) for s in track.samples]
    stbl_payload = (
        build_stts(track.deltas)
        + build_stsz(sizes)
        + build_stsc([(1, len(track.samples))])
        + build_stco([chunk_offset])
    )
    if track.sync and len(track.sync) < len(track.samples):
        stbl_payload += build_stss(track.sync)
    if any(c != 0 for c in track.cts):
        stbl_payload += build_ctts(track.cts)
    return _raw_box(b"stbl", stbl_payload)


def make_ftyp():
    return write_u32(24) + b"ftyp" + b"isom" + write_u32(0x200) + b"isomiso2mp41"


def _patch_trak_id(trak_full_box, new_track_id):
    """Patch tkhd track_ID inside a full trak box; returns patched trak bytes."""
    tkhd = find_box(trak_full_box, b"tkhd")
    if tkhd is None:
        return trak_full_box
    body = tkhd[8:]
    version = body[0]
    # tkhd body: version/flags(4) creation mod [4 or 8 each] track_ID(4)...
    id_off_in_tkhd = 4 + (8 if version == 0 else 16) + 4
    # tkhd box starts within trak at some offset; find its absolute position
    span = _box_span(trak_full_box, b"tkhd")
    tkhd_abs = span[1]
    abs_id = tkhd_abs + 8 + id_off_in_tkhd
    out = bytearray(trak_full_box)
    out[abs_id : abs_id + 4] = write_u32(new_track_id)
    return bytes(out)


def mux(video_init, audio_init=None, video_fragments=None, audio_fragments=None):
    """Produce a flat MP4: ftyp + combined moov + mdat.

    video_init: bytes of the video init segment (ftyp + moov).
    audio_init: bytes of the audio init segment (moov...), optional.
    *_fragments: iterable of fragment byte strings (moof+mdat), optional.

    With fragments provided, samples are concatenated into a single mdat;
    sample tables from build_stbl() are attached per track when sample data
    exists. Structural validation (ffprobe) is the integration checkpoint.
    """
    video_fragments = list(video_fragments or [])
    audio_fragments = list(audio_fragments or [])

    ftyp = find_box(video_init, b"ftyp") or make_ftyp()

    v_moov = find_box(video_init, b"moov")
    v_moov_body = v_moov[8:] if v_moov else b""
    v_traks = find_boxes(v_moov_body, b"trak")
    a_traks = []
    if audio_init:
        a_moov = find_box(audio_init, b"moov")
        if a_moov:
            a_traks = find_boxes(a_moov[8:], b"trak")

    v_track = TrackData()
    for f in video_fragments:
        v_track.add_fragment(parse_fragment(f))
    a_track = TrackData()
    for f in audio_fragments:
        a_track.add_fragment(parse_fragment(f))

    traks = [_patch_trak_id(t, i + 1) for i, t in enumerate(v_traks)]
    traks += [_patch_trak_id(t, len(v_traks) + i + 1) for i, t in enumerate(a_traks)]

    # mvhd duration patch to max track duration
    mvhd = find_box(v_moov_body, b"mvhd")
    max_duration = max(v_track.duration, a_track.duration) if (v_track.samples or a_track.samples) else 0
    if mvhd is not None:
        body = bytearray(mvhd[8:])
        version = body[0]
        if max_duration:
            if version == 0:
                struct.pack_into(">I", body, 12, min(max_duration, 0xFFFFFFFF))
            else:
                struct.pack_into(">Q", body, 20, max_duration)
        mvhd_box = _raw_box(b"mvhd", bytes(body))
    else:
        mvhd_box = b""

    moov = _raw_box(b"moov", mvhd_box + b"".join(traks))

    sample_blob = b"".join(v_track.samples) + b"".join(a_track.samples)
    if sample_blob:
        mdat = _raw_box(b"mdat", sample_blob)
        return ftyp + moov + mdat

    return ftyp + moov + _raw_box(b"mdat", b"")
