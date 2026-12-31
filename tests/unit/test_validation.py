from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages" / "schemas"))
sys.path.insert(0, str(ROOT / "services" / "gateway"))

from app.validation import MediaValidationError, validate_image_bytes  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"


def _make_image_bytes(fmt: str, size=(64, 48)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color=(120, 120, 120)).save(buf, format=fmt)
    return buf.getvalue()


@pytest.mark.parametrize("fixture_name", ["bus.jpg", "zidane.jpg"])
def test_real_ultralytics_fixture_images_pass(fixture_name):
    data = (FIXTURES / fixture_name).read_bytes()
    result = validate_image_bytes(data, max_bytes=10 * 1024 * 1024, max_pixels=40_000_000)
    assert result.media_type == "image/jpeg"
    assert result.width > 0 and result.height > 0
    assert result.size_bytes == len(data)


@pytest.mark.parametrize("fmt,expected_mime", [("PNG", "image/png"), ("WEBP", "image/webp")])
def test_png_and_webp_pass(fmt, expected_mime):
    data = _make_image_bytes(fmt)
    result = validate_image_bytes(data, max_bytes=1024 * 1024, max_pixels=1_000_000)
    assert result.media_type == expected_mime


def test_empty_bytes_rejected_422():
    with pytest.raises(MediaValidationError) as exc:
        validate_image_bytes(b"", max_bytes=1024, max_pixels=10000)
    assert exc.value.status_code == 422


def test_oversized_image_rejected_413():
    data = _make_image_bytes("PNG", size=(200, 200))
    with pytest.raises(MediaValidationError) as exc:
        validate_image_bytes(data, max_bytes=100, max_pixels=1_000_000)
    assert exc.value.status_code == 413


@pytest.mark.parametrize(
    "bad_bytes",
    [
        b"GIF89a\x01\x00\x01\x00",
        b"%PDF-1.7 fake document",
        b"not an image at all",
    ],
)
def test_spoofed_or_unsupported_format_rejected_415(bad_bytes):
    with pytest.raises(MediaValidationError) as exc:
        validate_image_bytes(bad_bytes, max_bytes=1024 * 1024, max_pixels=1_000_000)
    assert exc.value.status_code == 415


def test_corrupt_truncated_jpeg_rejected_422():
    real_jpg = (FIXTURES / "zidane.jpg").read_bytes()
    truncated = real_jpg[:40]
    with pytest.raises(MediaValidationError) as exc:
        validate_image_bytes(truncated, max_bytes=1024 * 1024, max_pixels=40_000_000)
    assert exc.value.status_code == 422


def test_pixel_bomb_limit_rejected_422():
    data = _make_image_bytes("PNG", size=(200, 200))
    with pytest.raises(MediaValidationError) as exc:
        validate_image_bytes(data, max_bytes=1024 * 1024, max_pixels=10_000)
    assert exc.value.status_code == 422
    assert exc.value.code == "PIXEL_LIMIT_EXCEEDED"
