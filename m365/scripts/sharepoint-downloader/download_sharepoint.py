"""Compatibility shim so plan tests can `import download_sharepoint`."""
from main import acquire_token, main, parse_args  # noqa: F401
from video_download import download_video  # noqa: F401
