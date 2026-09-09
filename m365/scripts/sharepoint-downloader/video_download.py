"""Video download flow: agent-browser session capture + DASH download + mux.

Uses agent-browser (headless Chrome via CDP CLI) instead of Playwright:
- `agent-browser open <url>` loads the SharePoint/Teams recording page
- `eval` reads window.g_fileInfo for videoManifestUrl (DOM fallback path,
  same as the extension)
- `network requests` surfaces request headers to capture the short-lived
  x-spopactoken (session-bound token replay; no cookie extraction)
- `agent-browser close` ends the session

All agent-browser interaction funnels through run_agent_browser() so tests
can mock it.
"""
import json
import re
import subprocess

from drm import is_hard_drm


class DrmProtectedError(RuntimeError):
    """Raised when a stream is protected by a hard DRM scheme (Widevine/PlayReady/FairPlay)."""


def check_drm(manifest_text):
    """Raise DrmProtectedError if the manifest uses hard DRM (extension showDrmWarning port)."""
    if is_hard_drm(manifest_text):
        raise DrmProtectedError(
            "DRM_PROTECTED: This video is protected by digital rights management "
            "(Widevine/PlayReady/FairPlay) and cannot be downloaded."
        )


def run_agent_browser(*args, timeout=120):
    """Run an agent-browser CLI command; return parsed JSON output when possible."""
    cmd = ["agent-browser", *args]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0:
        raise RuntimeError(f"agent-browser {' '.join(args)} failed: {result.stderr.strip()}")
    out = result.stdout.strip()
    try:
        return json.loads(out)
    except (json.JSONDecodeError, ValueError):
        return out


def safe_filename(name):
    """Sanitize filename base to [a-zA-Z0-9 _-]; whitespace -> underscore."""
    s = re.sub(r"[^A-Za-z0-9\s_-]", "", name)
    s = re.sub(r"[\s]+", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s or "download"


def capture_browser_session(url):
    """Open url in agent-browser, capture manifest URL + auth token.

    Returns {"manifest_url": str, "token": str}. Raises RuntimeError with a
    clear message when the page doesn't expose a manifest (same UX as the
    extension's "no manifest found" error).
    """
    run_agent_browser("open", url)
    run_agent_browser("wait", "--load", "networkidle")

    # 1) DOM path: window.g_fileInfo (extension fallback)
    js = "JSON.stringify(window.g_fileInfo || {})"
    dom_raw = run_agent_browser("eval", js)
    if isinstance(dom_raw, str):
        try:
            dom_info = json.loads(dom_raw)
        except (json.JSONDecodeError, ValueError):
            dom_info = {}
    else:
        dom_info = dom_raw or {}

    manifest_url = (dom_info or {}).get("videoManifestUrl")
    if not manifest_url:
        raise RuntimeError(
            "No video manifest found on page (window.g_fileInfo.videoManifestUrl missing). "
            "Is this a SharePoint/Teams recording page?"
        )

    # 2) Network path: find the manifest/segment request headers for the token
    token = None
    try:
        requests = run_agent_browser("network", "requests", "--json")
        entries = requests if isinstance(requests, list) else requests.get("requests", [])
        for entry in entries:
            headers = entry.get("headers") or entry.get("request", {}).get("headers") or {}
            tok = headers.get("x-spopactoken") or headers.get("X-SpoPacToken")
            if tok:
                token = tok
                break
    except (RuntimeError, KeyError, TypeError):
        pass
    if not token:
        raise RuntimeError(
            "Could not capture x-spopactoken from browser session. "
            "Ensure the recording page fully loaded and playback started."
        )

    return {"manifest_url": manifest_url, "token": token}


def fetch_manifest_text(session):
    """Fetch the DASH manifest text using the captured session token."""
    from segment_fetcher import fetch_with_retry

    headers = {"x-spopactoken": session["token"]}
    body, _ = fetch_with_retry(session["manifest_url"], headers=headers)
    return body.decode("utf-8", errors="replace")


def fetch_manifest(manifest_text, manifest_url):
    """Parse manifest text into tracks (thin wrapper for testability)."""
    from dash_parser import parse_dash_manifest

    return parse_dash_manifest(manifest_text, manifest_url)


def select_tracks(tracks, format_type):
    """Pick (primary_track, second_track_or_None) per requested format.

    video-audio -> (video, audio); video-only -> (video, None);
    audio-m4a -> (audio, None).
    """
    video = max((t for t in tracks if t["type"] == "video"), key=lambda t: t.get("bandwidth", 0), default=None)
    audio = max((t for t in tracks if t["type"] == "audio"), key=lambda t: t.get("bandwidth", 0), default=None)
    if format_type == "video-only":
        if video is None:
            raise RuntimeError("No video track found in manifest.")
        return video, None
    if format_type == "audio-m4a":
        if audio is None:
            raise RuntimeError("No audio track found in manifest.")
        return audio, None
    # video-audio
    if video is None or audio is None:
        raise RuntimeError("Manifest missing video or audio track for video-audio format.")
    return video, audio


def download_video(url, format_type, filename, concurrency=4, token=None):
    """End-to-end video/audio download: capture session, fetch, decrypt, mux."""
    from mux_builder import mux
    from segment_fetcher import decrypt_segment, fetch_with_retry, fetch_segments_concurrent

    session = capture_browser_session(url)
    token = token or session["token"]
    headers = {"x-spopactoken": token}

    manifest_text = fetch_manifest_text(session)
    check_drm(manifest_text)  # reject hard-DRM streams before any segment download
    tracks = fetch_manifest(manifest_text, session["manifest_url"])
    video, audio = select_tracks(tracks, format_type)

    def fetch_track(track):
        init_body, _ = fetch_with_retry(track["initUrl"], headers=headers)
        segments = fetch_segments_concurrent(track["segments"], headers=headers, concurrency=concurrency)
        enc = track.get("encryption")
        if enc:
            # AES-128-CBC: key from keyUriTemplate (per KeyId), IV from manifest
            from segment_fetcher import compute_backoff  # noqa: F401  (kept for parity)

            key_uri = enc.get("keyUriTemplate")
            if key_uri:
                key_resp, _ = fetch_with_retry(key_uri, headers=headers)
                crypto_key = key_resp
            else:
                raise RuntimeError("Encrypted stream missing keyUriTemplate; cannot decrypt.")
            iv = enc.get("iv") or b"\x00" * 16
            init_body = decrypt_segment(init_body, crypto_key, iv) if len(init_body) % 16 == 0 else init_body
            segments = [
                decrypt_segment(body, crypto_key, iv) if len(body) % 16 == 0 else body
                for body in segments
            ]
        return init_body, segments

    ext = ".m4a" if format_type == "audio-m4a" else ".mp4"
    out_path = safe_filename(filename) + ext

    if format_type == "audio-m4a":
        init, segs = fetch_track(audio)
        print(f"Downloading segments... ({len(segs)}/{len(segs)})")
        audio_init = init
        content = audio_init + b"".join(segs)
    else:
        v_init, v_segs = fetch_track(video)
        a_init, a_segs = fetch_track(audio) if audio else (None, [])
        print(f"Downloading segments... ({len(v_segs) + len(a_segs)}/{len(v_segs) + len(a_segs)})")
        print("Muxing tracks...")
        content = mux(v_init, a_init, video_fragments=v_segs, audio_fragments=a_segs)

    with open(out_path, "wb") as f:
        f.write(content)
    print(f"Download complete! -> {out_path}")
    return out_path
