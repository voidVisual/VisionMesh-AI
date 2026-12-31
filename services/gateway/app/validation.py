from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Tuple

from PIL import Image, UnidentifiedImageError


@dataclass(frozen=True)
class ValidatedImage:
    content: bytes
    media_type: str
    width: int
    height: int
    size_bytes: int


class MediaValidationError(Exception):
    """Domain error mapped cleanly to safe HTTP responses (no stack traces)."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def detect_image_magic_type(data: bytes) -> str:
    """Inspect magic bytes instead of trusting Content-Type or filename extension."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(data) >= 12 and data[0:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    raise MediaValidationError(
        status_code=415,
        code="UNSUPPORTED_MEDIA_TYPE",
        message="Only JPEG, PNG, and WebP images are accepted.",
    )


def validate_image_bytes(
    data: bytes,
    max_bytes: int,
    max_pixels: int,
) -> ValidatedImage:
    """Enforce size limit (413), magic bytes (415), decode integrity & pixel cap (422)."""
    if not data:
        raise MediaValidationError(
            status_code=422,
            code="CORRUPT_MEDIA",
            message="Uploaded image file is empty.",
        )

    size_bytes = len(data)
    if size_bytes > max_bytes:
        raise MediaValidationError(
            status_code=413,
            code="PAYLOAD_TOO_LARGE",
            message=f"Image exceeds maximum allowed size of {max_bytes} bytes.",
        )

    media_type = detect_image_magic_type(data)

    # First verify header and dimensions before full pixel decode (pixel-bomb guard)
    try:
        with Image.open(io.BytesIO(data)) as img:
            width, height = img.size
            if width <= 0 or height <= 0:
                raise MediaValidationError(
                    status_code=422,
                    code="CORRUPT_MEDIA",
                    message="Image dimensions are invalid.",
                )
            if width * height > max_pixels:
                raise MediaValidationError(
                    status_code=422,
                    code="PIXEL_LIMIT_EXCEEDED",
                    message=f"Image exceeds maximum decoded pixel limit ({max_pixels}).",
                )
            img.verify()

        # Re-open and actually decode pixels to catch truncated streams
        with Image.open(io.BytesIO(data)) as img_decoded:
            img_decoded.load()
            size: Tuple[int, int] = img_decoded.size
    except MediaValidationError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise MediaValidationError(
            status_code=422,
            code="CORRUPT_MEDIA",
            message="Uploaded image could not be decoded safely.",
        )

    return ValidatedImage(
        content=data,
        media_type=media_type,
        width=size[0],
        height=size[1],
        size_bytes=size_bytes,
    )


def validate_video_bytes(data: bytes, max_bytes: int) -> None:
    """Validate bounded short MP4 upload via size cap (413) and ftyp signature (415)."""
    if not data:
        raise MediaValidationError(
            status_code=422,
            code="CORRUPT_MEDIA",
            message="Uploaded video file is empty.",
        )
    if len(data) > max_bytes:
        raise MediaValidationError(
            status_code=413,
            code="PAYLOAD_TOO_LARGE",
            message=f"Video exceeds maximum allowed size of {max_bytes} bytes.",
        )
    # ISO BMFF MP4 container starts with 4-byte box size followed by 'ftyp'
    if len(data) < 12 or data[4:8] != b"ftyp":
        raise MediaValidationError(
            status_code=415,
            code="UNSUPPORTED_MEDIA_TYPE",
            message="Only MP4 videos are accepted.",
        )
