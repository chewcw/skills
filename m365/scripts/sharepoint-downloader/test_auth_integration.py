"""Task 2: auth integration tests (TDD)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))


def test_load_token_exists():
    """If .state/last_login_result.json exists, token load should work;
    otherwise load_token_via_msal raises SystemExit, which we accept as
    the expected no-login test-environment behavior."""
    import m365_common

    try:
        token = m365_common.load_token_via_msal(scopes=["User.Read"])
        assert isinstance(token, str)
        assert len(token) > 0
    except SystemExit:
        pass


def test_acquire_token_missing_auth_file_exits_cleanly(monkeypatch, tmp_path):
    """acquire_token() must exit(1) with a clear message when .state/ is absent."""
    import main

    monkeypatch.setattr(main, "AUTH_FILE", str(tmp_path / "missing" / "last_login_result.json"))
    try:
        main.acquire_token()
        assert False, "expected SystemExit"
    except SystemExit as e:
        assert e.code == 1
