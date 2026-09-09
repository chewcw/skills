"""Transcript download flow: Graph/SharePoint fetch + format conversion.

Prefers MSAL auth (m365_common.load_token_via_msal / graph_request) for
Graph-based transcript retrieval; falls back to a transcript URL fetched
with a browser-captured bearer token. When no transcript is available,
prints "No transcription access available" and returns None (SKILL rule:
never fabricate transcript content).
"""
import json


def _format_ext(fmt):
    return {"json": ".json", "vtt": ".vtt", "vtt-grouped": ".txt"}[fmt]


def _convert(transcript_text, fmt):
    from transcript_converter import to_grouped_vtt, to_vtt

    if fmt == "json":
        # Validate + pretty-print
        return json.dumps(json.loads(transcript_text), indent=2)
    if fmt == "vtt":
        return to_vtt(transcript_text)
    return to_grouped_vtt(transcript_text)


def fetch_transcript_text(url, token=None):
    """Fetch transcript JSON for a recording page URL.

    Strategy:
      1. Graph path: find onlineMeeting from the page's meeting context and
         list /onlineMeetings/{id}/transcripts.
      2. Direct SharePoint path: try `<url>/media/transcripts` with the MSAL
         bearer (or browser-captured token passed via `token`).

    Returns transcript JSON text, or None when unavailable.
    """
    from m365_common import graph_request, load_token_via_msal

    token = token or load_token_via_msal(
        scopes=["OnlineMeetingTranscript.Read.All", "CallTranscript.Read.All", "User.Read"]
    )

    # Direct SharePoint transcripts endpoint (matches browser extension path)
    transcripts_url = url.rstrip("/") + "/media/transcripts"
    result = graph_request(transcripts_url, token) if transcripts_url.startswith("http") else None
    # graph_request targets Graph base; SharePoint URLs need direct fetch
    if result is None and "graph.microsoft.com" not in transcripts_url:
        import urllib.error
        import urllib.request

        req = urllib.request.Request(
            transcripts_url,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except (urllib.error.HTTPError, urllib.error.URLError):
            return None
    if result and result.get("value"):
        first = result["value"][0]
        content_url = first.get("transcriptContentUrl")
        if content_url:
            import urllib.error
            import urllib.request

            req = urllib.request.Request(
                content_url, headers={"Authorization": f"Bearer {token}"}
            )
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    return resp.read().decode("utf-8", errors="replace")
            except (urllib.error.HTTPError, urllib.error.URLError):
                return None
    return None


def download_transcript(url, transcript_format, filename, token=None, transcript_text=None):
    """Download and convert a transcript. Returns output path, or None if unavailable."""
    if transcript_text is None:
        transcript_text = fetch_transcript_text(url, token=token)
    if not transcript_text:
        print("No transcription access available.")
        return None

    content = _convert(transcript_text, transcript_format)
    from video_download import safe_filename

    out_path = safe_filename(filename) + _format_ext(transcript_format)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Download complete! -> {out_path}")
    return out_path
