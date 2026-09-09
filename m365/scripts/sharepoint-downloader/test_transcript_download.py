"""Task 9: transcript download flow tests (TDD, mocked network)."""
import json
import os
import sys
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

TRANSCRIPT = json.dumps(
    {
        "entries": [
            {"startOffset": "00:00:01.000", "endOffset": "00:00:03.000",
             "speakerDisplayName": "Alice", "text": "Hello"},
            {"startOffset": "00:00:03.000", "endOffset": "00:00:05.000",
             "speakerDisplayName": "Bob", "text": "Hi"},
        ]
    }
)


def test_transcript_download_exists():
    from download_sharepoint import download_transcript

    assert callable(download_transcript)


def test_download_transcript_json(tmp_path):
    from transcript_download import download_transcript

    out = download_transcript(
        "https://test.sharepoint.com/stream.aspx", "json", str(tmp_path / "out"),
        transcript_text=TRANSCRIPT,
    )
    assert out.endswith(".json")
    with open(out) as f:
        assert json.load(f)["entries"][0]["text"] == "Hello"


def test_download_transcript_vtt(tmp_path):
    from transcript_download import download_transcript

    out = download_transcript(
        "https://test.sharepoint.com/stream.aspx", "vtt", str(tmp_path / "out"),
        transcript_text=TRANSCRIPT,
    )
    assert out.endswith(".vtt")
    content = open(out).read()
    assert "WEBVTT" in content
    assert "Alice" in content


def test_download_transcript_grouped(tmp_path):
    from transcript_download import download_transcript

    out = download_transcript(
        "https://test.sharepoint.com/stream.aspx", "vtt-grouped", str(tmp_path / "out"),
        transcript_text=TRANSCRIPT,
    )
    assert out.endswith(".txt")
    content = open(out).read()
    assert "Alice: Hello" in content
    assert "Bob: Hi" in content


def test_no_transcript_message(tmp_path, capsys):
    """Missing transcript must produce the SKILL-mandated message, not fabricated content."""
    from transcript_download import download_transcript

    out = download_transcript(
        "https://test.sharepoint.com/stream.aspx", "vtt", str(tmp_path / "out"),
        transcript_text=None,
    )
    captured = capsys.readouterr()
    assert "No transcription access available" in captured.out
    assert out is None
