"""Task 10: DRM detection tests (TDD)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

WIDEVINE = "edef8ba9-79d6-4ace-a3c8-27dcd51d21ed"
PLAYREADY = "9a04f079-9840-4286-ab92-e65be0885f95"
FAIRPLAY = "94ce86fb-07ff-4f43-adb8-93d2fa968ca2"


def test_hard_drm_detected():
    from download_sharepoint import is_hard_drm

    xml = f'<ContentProtection schemeIdUri="{WIDEVINE}"/>'
    assert is_hard_drm(xml) is True


def test_each_scheme_detected():
    from download_sharepoint import is_hard_drm

    for scheme in (PLAYREADY, FAIRPLAY):
        assert is_hard_drm(f'<ContentProtection schemeIdUri="urn:{scheme}"/>') is True


def test_clean_manifest_not_flagged():
    from download_sharepoint import is_hard_drm

    # AES-128-CBC (DASH-SEA) is NOT hard DRM — it's decryptable
    xml = '<ContentProtection schemeIdUri="urn:mpeg:dash:sea:2012"/>'
    assert is_hard_drm(xml) is False


def test_drm_protected_error():
    from video_download import DrmProtectedError

    assert issubclass(DrmProtectedError, RuntimeError)


def test_check_drm_raises():
    from video_download import check_drm

    try:
        check_drm(f'<MPD><ContentProtection schemeIdUri="{WIDEVINE}"/></MPD>')
        assert False, "expected DrmProtectedError"
    except RuntimeError as e:
        assert "DRM" in str(e)
