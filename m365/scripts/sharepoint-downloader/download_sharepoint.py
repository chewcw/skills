"""Compatibility shim so plan tests can `import download_sharepoint`."""
from main import acquire_token, main, parse_args  # noqa: F401
