"""Task 6: AES-128-CBC decrypt tests (TDD)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))


def test_decrypt_segment_exists():
    from segment_fetcher import decrypt_segment

    assert callable(decrypt_segment)


def test_decrypt_roundtrip():
    """Encrypt known plaintext with AES-128-CBC, then decrypt back."""
    import urllib3  # noqa: F401  (present in venv; harmless if unused)

    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    from segment_fetcher import decrypt_segment

    key = bytes(range(16))  # AES-128 key
    iv = bytes(range(16))
    plaintext = b"sharepoint segment payload" * 10  # not padded, multiple of 16

    # Pad to block size with PKCS7 to mirror real encrypted segments
    pad_len = 16 - (len(plaintext) % 16)
    padded = plaintext + bytes([pad_len]) * pad_len
    enc = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    ciphertext = enc.update(padded) + enc.finalize()

    decrypted = decrypt_segment(ciphertext, key, iv)
    assert decrypted[: len(plaintext)] == plaintext


def test_unpadded_decrypt_exact_block_multiple():
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    from segment_fetcher import decrypt_segment

    key = bytes(16)
    iv = bytes(16)
    block = b"A" * 32  # 2 blocks, no padding
    enc = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    ciphertext = enc.update(block) + enc.finalize()

    assert decrypt_segment(ciphertext, key, iv) == block
