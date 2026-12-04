"""Application-level encryption and private storage helpers for sensitive documents (National IDs)."""
import base64
import hashlib
import hmac
import logging
import os
import re
from pathlib import Path
from uuid import uuid4

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from .validators import to_ascii_digits

logger = logging.getLogger(__name__)
_DEV_FALLBACK_FERNET_KEY: bytes | None = None


def _get_fernet() -> Fernet:
    global _DEV_FALLBACK_FERNET_KEY
    key = getattr(settings, "ID_ENCRYPTION_KEY", "")
    if not key:
        if not settings.DEBUG:
            raise ImproperlyConfigured("ID_ENCRYPTION_KEY must be set when DEBUG is False.")
        if _DEV_FALLBACK_FERNET_KEY is None:
            # Deterministic derivation from SECRET_KEY in local dev only when explicit key is absent.
            digest = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
            _DEV_FALLBACK_FERNET_KEY = base64.urlsafe_b64encode(digest)
            logger.warning("ID_ENCRYPTION_KEY not set; using derived dev-only encryption key.")
        return Fernet(_DEV_FALLBACK_FERNET_KEY)

    key_bytes = key.encode("utf-8") if isinstance(key, str) else key
    return Fernet(key_bytes)


def encrypt_bytes(plaintext: bytes) -> bytes:
    """Encrypt raw bytes using Fernet (AES-CBC + HMAC-SHA256)."""
    return _get_fernet().encrypt(plaintext)


def decrypt_bytes(ciphertext: bytes) -> bytes:
    """Decrypt Fernet-encrypted bytes."""
    try:
        return _get_fernet().decrypt(ciphertext)
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt sensitive document with configured key.") from exc


def compute_id_hmac(raw_national_id: str) -> str:
    """Compute a keyed HMAC-SHA256 digest of a normalized 14-digit national ID."""
    normalized = re.sub(r"\D", "", to_ascii_digits(raw_national_id))
    secret = settings.ID_HASH_SECRET.encode("utf-8")
    return hmac.new(secret, normalized.encode("utf-8"), hashlib.sha256).hexdigest()


class PrivateEncryptedStorage:
    """Stores encrypted blobs outside public MEDIA_ROOT (local private dir or private S3 bucket)."""

    def _local_path(self, relative_key: str) -> Path:
        root = Path(settings.PRIVATE_STORAGE_ROOT).resolve()
        candidate = (root / relative_key).resolve()
        if root not in candidate.parents and candidate != root:
            raise ValueError("Invalid private storage path traversal attempt.")
        return candidate

    def save_encrypted(self, raw_bytes: bytes, prefix: str = "national_ids", ext: str = "bin") -> str:
        encrypted = encrypt_bytes(raw_bytes)
        relative_key = f"{prefix}/{uuid4().hex}.{ext}.enc"
        if getattr(settings, "STORAGE_BACKEND", "local") == "s3":
            import boto3

            client = boto3.client(
                "s3",
                endpoint_url=os.environ.get("AWS_S3_ENDPOINT_URL") or None,
                region_name=os.environ.get("AWS_S3_REGION_NAME", "eu-central-1"),
            )
            bucket = os.environ.get("AWS_PRIVATE_STORAGE_BUCKET_NAME") or os.environ.get("AWS_STORAGE_BUCKET_NAME")
            client.put_object(Bucket=bucket, Key=relative_key, Body=encrypted, ServerSideEncryption="AES256")
            return relative_key

        target = self._local_path(relative_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(encrypted)
        return relative_key

    def read_decrypted(self, relative_key: str) -> bytes:
        if getattr(settings, "STORAGE_BACKEND", "local") == "s3":
            import boto3

            client = boto3.client(
                "s3",
                endpoint_url=os.environ.get("AWS_S3_ENDPOINT_URL") or None,
                region_name=os.environ.get("AWS_S3_REGION_NAME", "eu-central-1"),
            )
            bucket = os.environ.get("AWS_PRIVATE_STORAGE_BUCKET_NAME") or os.environ.get("AWS_STORAGE_BUCKET_NAME")
            obj = client.get_object(Bucket=bucket, Key=relative_key)
            encrypted = obj["Body"].read()
        else:
            target = self._local_path(relative_key)
            encrypted = target.read_bytes()
        return decrypt_bytes(encrypted)

    def delete(self, relative_key: str) -> bool:
        if not relative_key:
            return False
        if getattr(settings, "STORAGE_BACKEND", "local") == "s3":
            import boto3

            client = boto3.client(
                "s3",
                endpoint_url=os.environ.get("AWS_S3_ENDPOINT_URL") or None,
                region_name=os.environ.get("AWS_S3_REGION_NAME", "eu-central-1"),
            )
            bucket = os.environ.get("AWS_PRIVATE_STORAGE_BUCKET_NAME") or os.environ.get("AWS_STORAGE_BUCKET_NAME")
            client.delete_object(Bucket=bucket, Key=relative_key)
            return True

        target = self._local_path(relative_key)
        if target.is_file():
            target.unlink()
            return True
        return False


private_encrypted_storage = PrivateEncryptedStorage()
