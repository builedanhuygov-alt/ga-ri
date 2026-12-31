"""
GARI AI LAB — Private Image Security, Validation & Signed Delivery (gari_image_security.py)
Provides:
- Strict upload validation (size, extension, magic/PIL decode, decompression bomb limit, dimensions)
- Safe path resolution preventing directory traversal
- Collision-free UUID filename generation
- HMAC-SHA256 short-lived signed image URLs
- Authenticated & ownership-checked private image delivery
"""

import hashlib
import hmac
import io
import logging
import os
import secrets
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from PIL import Image, ImageOps

import gari_config
import gari_database

logger = logging.getLogger("gari_image_security")

# Decompression bomb limit: 25 megapixels
MAX_IMAGE_PIXELS = int(os.getenv("GARI_MAX_IMAGE_PIXELS", "25000000"))
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

MIN_IMAGE_DIM = 32
MAX_IMAGE_DIM = 8192

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
FORMAT_TO_EXT_MIME: Dict[str, Tuple[str, str]] = {
    "JPEG": (".jpg", "image/jpeg"),
    "PNG": (".png", "image/png"),
    "WEBP": (".webp", "image/webp"),
    "BMP": (".bmp", "image/bmp"),
}

_EPHEMERAL_SIGNING_SECRET = secrets.token_urlsafe(32)


def _get_signing_key() -> bytes:
    secret = (
        gari_config.SESSION_SECRET
        or gari_config.JWT_SECRET
        or os.getenv("GARI_IMAGE_SIGNING_SECRET", "")
        or _EPHEMERAL_SIGNING_SECRET
    )
    return secret.encode("utf-8")


def validate_and_decode_image(
    raw_bytes: bytes,
    original_filename: Optional[str] = None,
    max_bytes: Optional[int] = None,
) -> Tuple[Image.Image, str, str]:
    """
    Validates raw uploaded bytes as a safe, non-malformed image.
    Returns (rgb_image, safe_extension, mime_type).
    Raises ValueError on any validation failure.
    """
    limit = max_bytes or gari_config.MAX_UPLOAD_SIZE_BYTES
    if not raw_bytes:
        raise ValueError("Tệp hình ảnh rỗng.")
    if len(raw_bytes) > limit:
        raise ValueError(f"Kích thước tệp vượt quá giới hạn cho phép ({limit // (1024 * 1024)} MB).")

    if original_filename:
        ext = Path(original_filename).suffix.lower()
        if ext and ext not in ALLOWED_EXTENSIONS:
            raise ValueError(f"Định dạng tệp '{ext}' không được hỗ trợ. Chỉ chấp nhận JPG, PNG, WEBP, BMP.")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as probe:
            fmt = (probe.format or "").upper()
            probe.verify()
    except Image.DecompressionBombError as exc:
        raise ValueError("Ảnh vượt quá giới hạn pixel an toàn (Decompression Bomb).") from exc
    except Exception as exc:
        raise ValueError("Tệp tải lên không phải hình ảnh hợp lệ hoặc đã bị hỏng.") from exc

    if fmt not in FORMAT_TO_EXT_MIME:
        raise ValueError(f"Định dạng ảnh '{fmt or 'unknown'}' không được phép.")

    try:
        img = Image.open(io.BytesIO(raw_bytes))
        img = ImageOps.exif_transpose(img)
        img.load()
    except Image.DecompressionBombError as exc:
        raise ValueError("Ảnh vượt quá giới hạn pixel an toàn.") from exc
    except Exception as exc:
        raise ValueError("Không thể giải mã nội dung hình ảnh.") from exc

    w, h = img.size
    if w < MIN_IMAGE_DIM or h < MIN_IMAGE_DIM:
        raise ValueError(f"Kích thước ảnh quá nhỏ ({w}x{h}). Tối thiểu {MIN_IMAGE_DIM}x{MIN_IMAGE_DIM}px.")
    if w > MAX_IMAGE_DIM or h > MAX_IMAGE_DIM:
        raise ValueError(f"Kích thước ảnh quá lớn ({w}x{h}). Tối đa {MAX_IMAGE_DIM}x{MAX_IMAGE_DIM}px.")

    if img.mode != "RGB":
        img = img.convert("RGB")

    safe_ext, mime_type = FORMAT_TO_EXT_MIME[fmt]
    return img, safe_ext, mime_type


def generate_safe_filename(prefix: str = "upload", ext: str = ".jpg") -> str:
    """Generate a collision-free filename with no user-controlled path segments."""
    clean_prefix = "".join(c for c in prefix if c.isalnum() or c in ("_", "-")) or "upload"
    clean_ext = ext if ext in ALLOWED_EXTENSIONS else ".jpg"
    return f"{clean_prefix}_{int(time.time())}_{uuid.uuid4().hex[:12]}{clean_ext}"


def resolve_safe_upload_path(filename: str, uploads_dir: Optional[Path] = None) -> Path:
    """
    Resolve a filename strictly inside uploads_dir, blocking any path traversal.
    Raises ValueError if invalid.
    """
    if not filename or "\x00" in filename:
        raise ValueError("Invalid filename")
    if "/" in filename or "\\" in filename or ".." in filename:
        raise ValueError("Path traversal detected")

    base_dir = (uploads_dir or gari_config.UPLOADS_DIR).resolve()
    candidate = (base_dir / filename).resolve()
    if not candidate.is_relative_to(base_dir) or candidate == base_dir:
        raise ValueError("Path escapes upload directory")
    return candidate


def sign_image_url(
    filename: str,
    user_id: Optional[int] = None,
    ttl_seconds: int = 900,
    prefix: str = "/api/uploads",
) -> str:
    """Create a short-lived HMAC-signed URL for private image delivery."""
    clean_name = Path(filename).name
    exp = int(time.time()) + max(30, ttl_seconds)
    uid_str = str(user_id) if user_id is not None else ""
    msg = f"{clean_name}:{exp}:{uid_str}".encode("utf-8")
    sig = hmac.new(_get_signing_key(), msg, hashlib.sha256).hexdigest()
    qs = f"exp={exp}&sig={sig}"
    if uid_str:
        qs += f"&uid={uid_str}"
    return f"{prefix.rstrip('/')}/{clean_name}?{qs}"


def verify_signed_image_token(
    filename: str,
    sig: Optional[str],
    exp: Optional[int],
    uid: Optional[str] = None,
) -> bool:
    """Verify HMAC-SHA256 signed URL parameters."""
    if not sig or exp is None:
        return False
    try:
        if int(exp) < int(time.time()):
            return False
    except (TypeError, ValueError):
        return False

    clean_name = Path(filename).name
    uid_str = str(uid) if uid is not None else ""
    msg = f"{clean_name}:{int(exp)}:{uid_str}".encode("utf-8")
    expected = hmac.new(_get_signing_key(), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, str(sig))


def is_user_authorized_for_image(filename: str, user: Dict[str, Any]) -> bool:
    """
    Verify server-side ownership/authorization for a private uploaded/diagnostic image.
    Admins and certified experts reviewing cases have access; regular users only see their own files.
    """
    if not user:
        return False
    if user.get("is_admin") or user.get("is_host_admin") or user.get("is_expert"):
        return True

    user_id = user.get("id")
    if user_id is None:
        return False

    clean_name = Path(filename).name
    like_pattern = f"%{clean_name}%"

    try:
        with gari_database.get_connection() as conn:
            cur = conn.cursor()
            # 1. Check diagnoses owned by user (original, attention, or overlay)
            cur.execute(
                """
                SELECT 1 FROM diagnoses
                WHERE user_id = ?
                  AND (image_url LIKE ? OR attention_image_url LIKE ? OR overlay_image_url LIKE ? OR localization_json LIKE ?)
                LIMIT 1
                """,
                (user_id, like_pattern, like_pattern, like_pattern, like_pattern),
            )
            if cur.fetchone():
                return True

            # 2. Check field_images if table exists
            cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='field_images'"
            )
            if cur.fetchone():
                cur.execute(
                    """
                    SELECT 1 FROM field_images
                    WHERE user_id = ? AND (image_url LIKE ? OR filename = ?)
                    LIMIT 1
                    """,
                    (user_id, like_pattern, clean_name),
                )
                if cur.fetchone():
                    return True
    except Exception as exc:
        logger.warning("Authorization check for image '%s' failed: %s", clean_name, exc)
        return False

    return False
