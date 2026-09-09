"""Compatibility shim so plan tests can `import download_sharepoint`."""
from drm import is_hard_drm  # noqa: F401
from main import acquire_token, main, parse_args  # noqa: F401
from transcript_download import download_transcript  # noqa: F401
from video_download import download_video  # noqa: F401
