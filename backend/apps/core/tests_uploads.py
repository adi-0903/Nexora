"""Security tests for file uploads: magic bytes, size caps, random filenames, expiring signed URLs."""
import io
import re
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from PIL import Image
from rest_framework import serializers
from rest_framework.test import APIRequestFactory

from apps.core.validators import (
    ALLOWED_DOCUMENT_EXTENSIONS,
    ALLOWED_IMAGE_EXTENSIONS,
    ALLOWED_RECORDING_EXTENSIONS,
    DEFAULT_SIGNED_URL_TTL_SECONDS,
    MAX_DOCUMENT_BYTES,
    MAX_PROFILE_IMAGE_BYTES,
    MAX_VIDEO_BYTES,
    RandomUploadPath,
    build_signed_file_token,
    generate_random_filename,
    validate_uploaded_file,
    verify_signed_file_token,
)
from apps.core.views import SignedMediaDownloadView


def _make_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new('RGB', (4, 4), color=(163, 230, 53)).save(buf, format='PNG')
    return buf.getvalue()


class FileUploadSecurityTests(SimpleTestCase):
    def test_renamed_exe_as_jpg_rejected(self):
        fake_jpg = SimpleUploadedFile(
            'avatar.jpg',
            b'MZ\x90\x00\x03\x00\x00\x00This program cannot be run in DOS mode',
            content_type='image/jpeg',
        )
        with self.assertRaises(serializers.ValidationError):
            validate_uploaded_file(fake_jpg, ALLOWED_IMAGE_EXTENSIONS, MAX_PROFILE_IMAGE_BYTES, kind='image', label='image')

    def test_renamed_html_as_pdf_rejected(self):
        fake_pdf = SimpleUploadedFile(
            'notes.pdf',
            b'<!DOCTYPE html><script>alert(1)</script>',
            content_type='application/pdf',
        )
        with self.assertRaises(serializers.ValidationError):
            validate_uploaded_file(fake_pdf, ALLOWED_DOCUMENT_EXTENSIONS, MAX_DOCUMENT_BYTES, kind='document', label='document')

    def test_double_extension_php_jpg_rejected(self):
        evil = SimpleUploadedFile('shell.php.jpg', _make_png_bytes(), content_type='image/jpeg')
        with self.assertRaises(serializers.ValidationError):
            validate_uploaded_file(evil, ALLOWED_IMAGE_EXTENSIONS, MAX_PROFILE_IMAGE_BYTES, kind='image', label='image')

    def test_fake_mp4_rejected(self):
        fake_video = SimpleUploadedFile('clip.mp4', b'MZ\x90\x00not-a-video', content_type='video/mp4')
        with self.assertRaises(serializers.ValidationError):
            validate_uploaded_file(fake_video, ALLOWED_RECORDING_EXTENSIONS, MAX_VIDEO_BYTES, kind='video', label='recording')

    def test_oversized_image_rejected(self):
        huge = SimpleUploadedFile('big.png', _make_png_bytes() + b'\x00' * (MAX_PROFILE_IMAGE_BYTES + 10), content_type='image/png')
        with self.assertRaises(serializers.ValidationError):
            validate_uploaded_file(huge, ALLOWED_IMAGE_EXTENSIONS, MAX_PROFILE_IMAGE_BYTES, kind='image', label='image')

    def test_valid_png_and_pdf_accepted(self):
        png = SimpleUploadedFile('photo.png', _make_png_bytes(), content_type='image/png')
        validate_uploaded_file(png, ALLOWED_IMAGE_EXTENSIONS, MAX_PROFILE_IMAGE_BYTES, kind='image', label='image')
        pdf = SimpleUploadedFile('syllabus.pdf', b'%PDF-1.7\n1 0 obj\n<<>>\nendobj\n', content_type='application/pdf')
        validate_uploaded_file(pdf, ALLOWED_DOCUMENT_EXTENSIONS, MAX_DOCUMENT_BYTES, kind='document', label='document')

    def test_random_upload_path_drops_original_filename(self):
        path = RandomUploadPath('profile_images')(None, '../../secret-name.png')
        self.assertNotIn('secret-name', path)
        self.assertNotIn('..', path)
        self.assertRegex(path, r'^profile_images/[0-9a-f]{32}\.png$')

        rand_name = generate_random_filename('my invoice.mp4')
        self.assertNotIn('invoice', rand_name)
        self.assertRegex(rand_name, r'^[0-9a-f]{32}\.mp4$')

    def test_signed_download_link_serves_file_and_blocks_tamper_and_expiry(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            sub = root / 'recordings'
            sub.mkdir()
            fpath = sub / 'abc123.mp4'
            fpath.write_bytes(b'\x00\x00\x00\x18ftypmp42test')

            with override_settings(MEDIA_ROOT=root):
                token = build_signed_file_token('recordings/abc123.mp4')
                factory = APIRequestFactory()
                req = factory.get(f'/api/v1/media/signed/{token}/')
                res = SignedMediaDownloadView.as_view()(req, token=token)
                self.assertEqual(res.status_code, 200)
                self.assertEqual(res['X-Content-Type-Options'], 'nosniff')
                self.assertIn('attachment', res['Content-Disposition'])
                res.close()

                # Tampered token rejected with 403
                bad_req = factory.get('/api/v1/media/signed/tampered/')
                bad_res = SignedMediaDownloadView.as_view()(bad_req, token=token + 'x')
                self.assertEqual(bad_res.status_code, 403)

                # Expired token rejected with 403
                with patch('apps.core.validators.DEFAULT_SIGNED_URL_TTL_SECONDS', -1):
                    exp_res = SignedMediaDownloadView.as_view()(req, token=token)
                    self.assertEqual(exp_res.status_code, 403)
