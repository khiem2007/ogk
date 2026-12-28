"""Small helpers shared by Agent SQLite stores."""

from contracts.storage_encryption import StorageCipher


def encode_storage_text(value: str, cipher: StorageCipher | None, *, context: str) -> str:
    return cipher.encrypt_text(value, context=context) if cipher is not None else value


def decode_storage_text(value: str, cipher: StorageCipher | None, *, context: str) -> str:
    if cipher is None:
        return value
    if not cipher.is_envelope(value):
        raise ValueError(f"unencrypted legacy value in {context}; run the explicit storage migration")
    return cipher.decrypt_text(value, context=context)
