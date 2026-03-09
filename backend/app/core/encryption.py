"""
Token encryption/decryption utilities

Uses Fernet (symmetric encryption) to securely store API tokens in the database.
"""
from cryptography.fernet import Fernet
from app.core.config import settings
import base64
import hashlib


def get_fernet_key() -> bytes:
    """
    Generate Fernet key from SECRET_KEY.
    Fernet requires a 32 url-safe base64-encoded bytes.
    """
    # Use SECRET_KEY to derive a Fernet key
    key = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
    return base64.urlsafe_b64encode(key)


def encrypt_token(token: str) -> str:
    """Encrypt a token for storage"""
    if not token:
        return ""

    fernet = Fernet(get_fernet_key())
    encrypted = fernet.encrypt(token.encode())
    return encrypted.decode()


def decrypt_token(encrypted_token: str) -> str:
    """Decrypt a stored token"""
    if not encrypted_token:
        return ""

    fernet = Fernet(get_fernet_key())
    decrypted = fernet.decrypt(encrypted_token.encode())
    return decrypted.decode()
