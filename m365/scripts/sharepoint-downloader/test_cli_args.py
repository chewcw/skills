"""Task 1: CLI args tests (TDD)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # download_sharepoint and siblings
sys.path.insert(0, os.path.dirname(HERE))  # scripts/ for m365_common


def test_cli_has_video_url_arg():
    import download_sharepoint

    args = download_sharepoint.parse_args(["--video-url", "https://example.com/stream.aspx"])
    assert args.video_url == "https://example.com/stream.aspx"
    assert args.format == "video-audio"


def test_cli_defaults():
    import download_sharepoint

    args = download_sharepoint.parse_args(["--video-url", "https://example.com/stream.aspx"])
    assert args.transcript_format == "vtt"
    assert args.filename == "download"
    assert args.concurrency == 4


def test_cli_format_choices():
    import download_sharepoint

    args = download_sharepoint.parse_args(
        ["--video-url", "https://example.com/stream.aspx", "--format", "audio-m4a", "--concurrency", "8"]
    )
    assert args.format == "audio-m4a"
    assert args.concurrency == 8
