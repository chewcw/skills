"""Task 4: DASH parser tests (TDD)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

SIMPLE_MANIFEST = (
    '<MPD xmlns="urn:mpeg:dash:schema:mpd:2011" type="static">'
    "<Period>"
    '<AdaptationSet contentType="video">'
    '<Representation id="v1" bandwidth="500000">'
    "<BaseURL>http://example.com/video/</BaseURL>"
    '<SegmentTemplate media="seg-$Number$.m4s" initialization="init.mp4" startNumber="1" duration="2000"/>'
    "</Representation>"
    "</AdaptationSet>"
    '<AdaptationSet contentType="audio">'
    '<Representation id="a1" bandwidth="128000">'
    "<BaseURL>http://example.com/audio/</BaseURL>"
    '<SegmentTemplate media="a-$Number$.m4s" initialization="ainit.mp4" startNumber="1" duration="2000"/>'
    "</Representation>"
    "</AdaptationSet>"
    "</Period>"
    "</MPD>"
)

AES_MANIFEST = (
    '<MPD xmlns="urn:mpeg:dash:schema:mpd:2011" type="static">'
    "<Period>"
    '<AdaptationSet contentType="video">'
    '<ContentProtection schemeIdUri="urn:mpeg:dash:sea:2012">'
    '<sea:SegmentEncryption xmlns:sea="urn:mpeg:dash:sea:2012" algorithm="AES-CBC">'
    "<sea:KeyUriTemplate>https://example.com/key?{%KeyId}</sea:KeyUriTemplate>"
    "<sea:IV>AAECAwQFBgcICQ==</sea:IV>"
    "</sea:SegmentEncryption>"
    "</ContentProtection>"
    '<Representation id="v1" bandwidth="500000">'
    '<SegmentTemplate media="seg-$Number$.m4s" initialization="init.mp4" startNumber="1" duration="2000"/>'
    "</Representation>"
    "</AdaptationSet>"
    "</Period>"
    "</MPD>"
)


def test_parse_simple_manifest():
    from dash_parser import parse_dash_manifest

    tracks = parse_dash_manifest(SIMPLE_MANIFEST, "http://example.com/manifest.xml")
    assert len(tracks) == 2
    video = [t for t in tracks if t["type"] == "video"][0]
    assert video["mimeType"].startswith("video/") or video["type"] == "video"
    assert video["initUrl"].startswith("http://example.com/video/")
    assert video["segments"][0].endswith("seg-1.m4s")
    assert len(video["segments"]) > 0


def test_segment_urls_absolute():
    from dash_parser import parse_dash_manifest

    tracks = parse_dash_manifest(SIMPLE_MANIFEST, "http://example.com/manifest.xml")
    audio = [t for t in tracks if t["type"] == "audio"][0]
    assert audio["segments"][0] == "http://example.com/audio/a-1.m4s"


def test_to_absolute():
    from dash_parser import to_absolute

    assert to_absolute("seg-1.m4s", "http://example.com/a/") == "http://example.com/a/seg-1.m4s"
    assert to_absolute("http://cdn.com/x.m4s", "http://example.com/a/") == "http://cdn.com/x.m4s"


def test_expand_template():
    from dash_parser import expand_template

    assert expand_template("seg-$Number$.m4s", {"Number": 5}) == "seg-5.m4s"
    assert expand_template("k?{%KeyId}", {"KeyId": "abc"}) == "k?abc"


def test_aes_cbc_info_extraction():
    from dash_parser import parse_dash_manifest

    tracks = parse_dash_manifest(AES_MANIFEST, "http://example.com/manifest.xml")
    video = tracks[0]
    enc = video.get("encryption")
    assert enc is not None
    assert enc["scheme"] == "AES-CBC"
    assert enc["keyUriTemplate"].startswith("https://example.com/key")
    assert isinstance(enc["iv"], bytes) and len(enc["iv"]) == 10
    assert video["segments"][0].endswith("seg-1.m4s")
