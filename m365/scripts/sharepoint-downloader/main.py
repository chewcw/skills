"""SharePoint/Teams recording downloader CLI.

Downloads video (MP4), audio (M4A), and transcript (JSON/VTT/grouped VTT)
from SharePoint/Teams recording pages, reusing the m365 skill's auth
patterns (.state/ files, MSAL silent refresh via m365_common).

Usage:
    python3 scripts/sharepoint-downloader/main.py --video-url <url> \
        --format video-audio --filename out --transcript-format vtt

Auth: run scripts/m365_login.py first; the CLI reuses the saved token via
m365_common.load_token_via_msal(). Video download additionally requires a
headless browser session (Playwright) to capture the short-lived
x-spopactoken; transcript download uses MSAL auth directly.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, SCRIPTS_DIR)

from m365_common import AUTH_FILE, load_token_via_msal  # noqa: E402


def parse_args(args=None):
    parser = argparse.ArgumentParser(
        description="Download SharePoint/Teams video/audio/transcript."
    )
    parser.add_argument("--video-url", required=True, help="SharePoint/Teams video page URL")
    parser.add_argument(
        "--format",
        choices=["video-audio", "audio-m4a", "video-only"],
        default="video-audio",
        help="What to download (default: video-audio)",
    )
    parser.add_argument(
        "--transcript-format",
        choices=["json", "vtt", "vtt-grouped"],
        default="vtt",
        help="Transcript output format (default: vtt)",
    )
    parser.add_argument("--filename", default="download", help="Output base filename")
    parser.add_argument(
        "--concurrency", type=int, default=4, choices=[1, 2, 4, 8, 16],
        help="Concurrent segment downloads (default: 4)",
    )
    return parser.parse_args(args)


def acquire_token():
    """Load MSAL token using SKILL patterns; exit with guidance if missing."""
    if not os.path.exists(AUTH_FILE):
        print(
            f"Error: {AUTH_FILE} not found. Run scripts/m365_login.py first.",
            file=sys.stderr,
        )
        sys.exit(1)
    return load_token_via_msal(
        scopes=["OnlineMeetingTranscript.Read.All", "CallTranscript.Read.All", "User.Read"]
    )


def main(args=None):
    parsed = parse_args(args)
    print(f"Video URL: {parsed.video_url}")
    print(f"Format: {parsed.format}")
    print(f"Concurrency: {parsed.concurrency}")

    # Transcript flow uses MSAL auth (no browser session needed).
    if parsed.transcript_format and parsed.format != "video-audio":
        pass  # handled below alongside video unless transcript-only

    try:
        from transcript_download import download_transcript
        from video_download import DrmProtectedError, download_video

        if parsed.format == "video-audio" or parsed.format in ("video-only", "audio-m4a"):
            try:
                download_video(
                    parsed.video_url,
                    parsed.format,
                    parsed.filename,
                    concurrency=parsed.concurrency,
                )
            except DrmProtectedError as e:
                print(str(e), file=sys.stderr)
                return 2
            except RuntimeError as e:
                print(f"Video download failed: {e}", file=sys.stderr)
                return 1

        if parsed.transcript_format:
            token = acquire_token()
            download_transcript(
                parsed.video_url,
                parsed.transcript_format,
                parsed.filename + "_transcript",
                token=token,
            )
    except SystemExit:
        raise
    return 0


if __name__ == "__main__":
    main()
