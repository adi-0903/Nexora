"""
Strict server-side input & file-upload validation helpers for NEXORA API.

- `StrictFieldsMixin` rejects unexpected extra or read-only fields with HTTP 400.
- `validate_uploaded_file` verifies extension allowlist, dangerous double extensions,
  max file size, real magic bytes, and Pillow image integrity (rejects renamed .exe/.html).
- `RandomUploadPath` renames every uploaded file to a random 32-hex UUID filename.
- `build_signed_file_url` / `verify_signed_file_token` create/verify expiring links for private files.
"""
import io
import os
import uuid
from urllib.parse import quote, urlparse

from django.core import signing
from django.utils.deconstruct import deconstructible
from rest_framework import serializers


class StrictFieldsMixin:
    """Reject any unexpected extra or read-only keys sent in a serializer payload."""

    def to_internal_value(self, data):
        if hasattr(data, 'keys'):
            allowed = {name for name, field in self.fields.items() if not field.read_only}
            incoming = set(data.keys())
            unknown = sorted(incoming - allowed)
            if unknown:
                raise serializers.ValidationError({
                    'non_field_errors': [
                        f"Unexpected field(s): {', '.join(str(k) for k in unknown)}."
                    ]
                })
        return super().to_internal_value(data)


def validate_strict_query(request, serializer_cls, ignore_pagination=True):
    """Validate `request.query_params` against a strict serializer."""
    params = getattr(request, 'query_params', request.GET)
    raw = {k: v for k, v in params.items()}
    if ignore_pagination:
        for key in ('page', 'page_size', 'ordering'):
            raw.pop(key, None)
    serializer = serializer_cls(data=raw)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def validate_http_url(value):
    """Ensure a URL uses http:// or https:// (blocks javascript:, data:, etc.)."""
    if not value:
        return value
    parsed = urlparse(str(value).strip())
    if parsed.scheme not in ('http', 'https') or not parsed.netloc:
        raise serializers.ValidationError('URL must start with http:// or https://.')
    return value


ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.webp'}
ALLOWED_DOCUMENT_EXTENSIONS = {'.pdf', '.doc', '.docx', '.ppt', '.pptx', '.txt', '.jpg', '.jpeg', '.png', '.webp'}
ALLOWED_RECORDING_EXTENSIONS = {'.mp4', '.mov', '.avi', '.mkv', '.webm'}
BLOCKED_DANGEROUS_EXTENSIONS = {
    '.exe', '.dll', '.bat', '.cmd', '.msi', '.ps1', '.sh', '.php', '.phtml',
    '.py', '.rb', '.pl', '.js', '.mjs', '.html', '.htm', '.svg', '.jsp', '.asp', '.aspx',
}

MAX_AI_IMAGE_BYTES = 5 * 1024 * 1024       # 5 MB
MAX_PROFILE_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_COURSE_IMAGE_BYTES = 5 * 1024 * 1024   # 5 MB
MAX_DOCUMENT_BYTES = 25 * 1024 * 1024      # 25 MB
MAX_VIDEO_BYTES = 100 * 1024 * 1024        # 100 MB
MAX_WEBHOOK_BYTES = 1 * 1024 * 1024        # 1 MB


def _read_header(file_obj, length=64) -> bytes:
    pos = None
    try:
        pos = file_obj.tell()
    except Exception:
        pass
    try:
        file_obj.seek(0)
        header = file_obj.read(length) or b''
    finally:
        try:
            file_obj.seek(pos if pos is not None else 0)
        except Exception:
            pass
    return header


def _matches_image_magic(header: bytes, ext: str) -> bool:
    if ext in ('.jpg', '.jpeg'):
        return header.startswith(b'\xff\xd8\xff')
    if ext == '.png':
        return header.startswith(b'\x89PNG\r\n\x1a\n')
    if ext == '.gif':
        return header.startswith((b'GIF87a', b'GIF89a'))
    if ext == '.webp':
        return len(header) >= 12 and header[:4] == b'RIFF' and header[8:12] == b'WEBP'
    return False


def _matches_video_magic(header: bytes, ext: str) -> bool:
    if ext in ('.mp4', '.mov'):
        return len(header) >= 12 and header[4:8] == b'ftyp'
    if ext in ('.webm', '.mkv'):
        return header.startswith(b'\x1a\x45\xdf\xa3')
    if ext == '.avi':
        return len(header) >= 12 and header[:4] == b'RIFF' and header[8:12] == b'AVI '
    return False


def _matches_document_magic(header: bytes, ext: str) -> bool:
    if ext in ALLOWED_IMAGE_EXTENSIONS:
        return _matches_image_magic(header, ext)
    if ext == '.pdf':
        return header.lstrip().startswith(b'%PDF-')
    if ext in ('.docx', '.pptx'):
        return header.startswith(b'PK\x03\x04') or header.startswith(b'PK\x05\x06')
    if ext in ('.doc', '.ppt'):
        return header.startswith(b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1')
    if ext == '.txt':
        if not header:
            return True
        if b'\x00' in header:
            return False
        if header.startswith((b'MZ', b'\x7fELF', b'#!/', b'<?php')):
            return False
        lowered = header.lstrip().lower()
        if lowered.startswith((b'<!doctype html', b'<html', b'<script', b'<svg')):
            return False
        try:
            header.decode('utf-8')
            return True
        except UnicodeDecodeError:
            return False
    return False


def _verify_image_integrity(file_obj) -> None:
    """Decode image metadata with Pillow to catch spoofed/corrupt files."""
    from PIL import Image
    pos = None
    try:
        pos = file_obj.tell()
    except Exception:
        pass
    try:
        file_obj.seek(0)
        raw = file_obj.read()
        with Image.open(io.BytesIO(raw)) as img:
            img.verify()
    except Exception:
        raise serializers.ValidationError('Uploaded file is not a valid or readable image.')
    finally:
        try:
            file_obj.seek(pos if pos is not None else 0)
        except Exception:
            pass


def validate_uploaded_extension(file_obj, allowed_extensions, label='file'):
    """Validate file extension against an allowlist and block dangerous extensions."""
    name = os.path.basename(getattr(file_obj, 'name', '') or '')
    parts = [p.lower() for p in name.split('.') if p]
    if len(parts) < 2:
        raise serializers.ValidationError(f'Invalid {label} name: file extension is required.')
    ext = f'.{parts[-1]}'
    # Block dangerous executable/script extensions even if hidden before final extension
    if any(f'.{p}' in BLOCKED_DANGEROUS_EXTENSIONS for p in parts[1:]):
        raise serializers.ValidationError(f'Unsupported or unsafe {label} extension.')
    if ext not in allowed_extensions:
        allowed_str = ', '.join(sorted(e.lstrip('.') for e in allowed_extensions))
        raise serializers.ValidationError(
            f'Invalid {label} type. Allowed types: {allowed_str}.'
        )
    return ext


def validate_uploaded_file(file_obj, allowed_extensions, max_bytes, kind='file', label='file'):
    """
    Full upload validation:
    1) Extension allowlist + dangerous double-extension block
    2) Maximum file size check
    3) Real file magic-bytes verification (ignores client Content-Type)
    4) Pillow integrity verification for images
    """
    ext = validate_uploaded_extension(file_obj, allowed_extensions, label=label)
    size = getattr(file_obj, 'size', 0) or 0
    if size <= 0:
        raise serializers.ValidationError(f'Uploaded {label} is empty.')
    if size > max_bytes:
        max_mb = round(max_bytes / (1024 * 1024))
        raise serializers.ValidationError(f'{label.capitalize()} must be {max_mb} MB or smaller.')

    header = _read_header(file_obj, 64)
    # Never allow obvious executable headers regardless of extension
    if header.startswith((b'MZ', b'\x7fELF')):
        raise serializers.ValidationError(f'Invalid {label} content: executable files are not allowed.')

    if kind == 'image':
        if not _matches_image_magic(header, ext):
            raise serializers.ValidationError(f'Invalid {label} content: file does not match {ext}.')
        _verify_image_integrity(file_obj)
    elif kind == 'video':
        if not _matches_video_magic(header, ext):
            raise serializers.ValidationError(f'Invalid {label} content: file does not match {ext}.')
    elif kind == 'document':
        if not _matches_document_magic(header, ext):
            raise serializers.ValidationError(f'Invalid {label} content: file does not match {ext}.')
        if ext in ALLOWED_IMAGE_EXTENSIONS:
            _verify_image_integrity(file_obj)

    return file_obj


@deconstructible
class RandomUploadPath:
    """Rename every uploaded file to a random UUID hex filename under a safe prefix."""

    def __init__(self, prefix: str):
        self.prefix = prefix.strip('/')

    def __call__(self, instance, filename: str) -> str:
        ext = os.path.splitext(os.path.basename(filename or ''))[1].lower()
        # Keep only safe alphanumeric extensions up to 10 chars
        if not ext.startswith('.') or len(ext) > 10 or not ext[1:].isalnum():
            ext = ''
        return f"{self.prefix}/{uuid.uuid4().hex}{ext}"


def generate_random_filename(original_name: str, fallback_ext: str = '.bin') -> str:
    """Return a random 32-hex UUID filename preserving only a safe extension."""
    ext = os.path.splitext(os.path.basename(original_name or ''))[1].lower()
    if not ext.startswith('.') or len(ext) > 10 or not ext[1:].isalnum():
        ext = fallback_ext
    return f"{uuid.uuid4().hex}{ext}"


_SIGNED_FILE_SALT = 'nexora.private_file.v1'
DEFAULT_SIGNED_URL_TTL_SECONDS = 900  # 15 minutes


def build_signed_file_token(stored_path: str, allowed_user_id: str | None = None) -> str:
    """Create a signed, expiring token referencing a stored file path."""
    signer = signing.TimestampSigner(salt=_SIGNED_FILE_SALT)
    payload = {'p': stored_path}
    if allowed_user_id:
        payload['u'] = str(allowed_user_id)
    return signer.sign_object(payload)


def verify_signed_file_token(token: str, max_age: int = DEFAULT_SIGNED_URL_TTL_SECONDS) -> dict:
    """Verify signed token signature and expiry; raises signing.BadSignature/SignatureExpired."""
    signer = signing.TimestampSigner(salt=_SIGNED_FILE_SALT)
    return signer.unsign_object(token, max_age=max_age)


def build_signed_file_url(stored_path: str, allowed_user_id: str | None = None) -> str:
    """Return the expiring API URL for a private stored file."""
    token = build_signed_file_token(stored_path, allowed_user_id=allowed_user_id)
    return f"/api/v1/media/signed/{quote(token, safe='')}/"
