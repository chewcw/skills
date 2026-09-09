"""Task 8: video download flow tests (TDD, mocked browser session)."""
import json
import os
import sys
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

MANIFEST_XML = (
    '<MPD xmlns="urn:mpeg:dash:schema:mpd:2011" type="static">'
    "<Period>"
    '<AdaptationSet contentType="video">'
    '<Representation id="v1" bandwidth="500000" mimeType="video/mp4">'
    '<SegmentTemplate media="http://cdn.example.com/video/seg-$Number$.m4s" '
    'initialization="http://cdn.example.com/video/init.mp4" startNumber="1" totalSegments="2"/>'
    "</Representation>"
    "</AdaptationSet>"
    '<AdaptationSet contentType="audio">'
    '<Representation id="a1" bandwidth="128000" mimeType="audio/mp4">'
    '<SegmentTemplate media="http://cdn.example.com/audio/seg-$Number$.m4s" '
    'initialization="http://cdn.example.com/audio/init.mp4" startNumber="1" totalSegments="2"/>'
    "</Representation>"
    "</AdaptationSet>"
    "</Period>"
    "</MPD>"
)


def test_video_download_flow_exists():
    from download_sharepoint import download_video

    assert callable(download_video)


def test_capture_session_parses_dom_and_network():
    """Browser session capture parses g_fileInfo + network request data."""
    from video_download import capture_browser_session

    fake_dom = json.dumps({"videoManifestUrl": "http://cdn.example.com/manifest.mpd"})
    fake_headers = [{"headers": {"x-spopactoken": "fake-token-123"}}]
    with patch("video_download.run_agent_browser") as m_eval:
        m_eval.side_effect = [
            None,  # open
            None,  # wait --load networkidle
            fake_dom,  # eval window.g_fileInfo
            fake_headers,  # network requests inspection
        ]
        session = capture_browser_session("https://test.sharepoint.com/stream.aspx")
    assert session["manifest_url"].endswith(".mpd")
    assert session["token"] == "fake-token-123"


def test_fetch_manifest_and_select_tracks():
    from video_download import fetch_manifest, select_tracks

    manifest_text = MANIFEST_XML
    tracks = fetch_manifest(manifest_text, "http://cdn.example.com/manifest.mpd")
    assert len(tracks) == 2

    video, audio = select_tracks(tracks, "video-audio")
    assert video["type"] == "video"
    assert audio["type"] == "audio"
    video_only, _ = select_tracks(tracks, "video-only")
    assert video_only["type"] == "video"
    audio_only, _ = select_tracks(tracks, "audio-m4a")
    assert audio_only["type"] == "audio"


def test_safe_filename():
    from video_download import safe_filename

    assert safe_filename("My Video: Final <Cut>?") == "My_Video_Final_Cut"
