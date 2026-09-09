"""Hard DRM detection for DASH manifests.

Detects scheme UUIDs that cannot be decrypted offline (same list as the
extension's showDrmWarning / HARD_DRM_SCHEMES):
- Widevine:  edef8ba9-79d6-4ace-a3c8-27dcd51d21ed
- PlayReady: 9a04f079-9840-4286-ab92-e65be0885f95
- FairPlay:  94ce86fb-07ff-4f43-adb8-93d2fa968ca2

AES-128-CBC (urn:mpeg:dash:sea:2012) is deliberately NOT flagged: it is the
decryptable scheme the pipeline supports.
"""

HARD_DRM_SCHEMES = (
    "edef8ba9-79d6-4ace-a3c8-27dcd51d21ed",  # Widevine
    "9a04f079-9840-4286-ab92-e65be0885f95",  # PlayReady
    "94ce86fb-07ff-4f43-adb8-93d2fa968ca2",  # FairPlay
)


def is_hard_drm(manifest_text):
    """True when the manifest references any hard-DRM ContentProtection scheme."""
    lowered = manifest_text.lower()
    return any(scheme in lowered for scheme in HARD_DRM_SCHEMES)
