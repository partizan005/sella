"""Framework-neutral binary integrity checks for DZ FastAPI media uploads."""

from __future__ import annotations

import hashlib
import os


def _env_megabytes(name: str, default_mb: int) -> int:
    try:
        value = int(os.getenv(name, str(default_mb)))
        return max(1, value) * 1024 * 1024
    except (TypeError, ValueError):
        return default_mb * 1024 * 1024


PRODUCT_IMAGE_MAX_BYTES = _env_megabytes("PRODUCT_IMAGE_MAX_MB", 3)
PRODUCT_VIDEO_MAX_BYTES = _env_megabytes("PRODUCT_VIDEO_MAX_MB", 25)
SHOP_LOGO_MAX_BYTES = _env_megabytes("SHOP_LOGO_MAX_MB", 4)
SELLER_MEDIA_DAILY_MAX_BYTES = _env_megabytes("SELLER_MEDIA_DAILY_MAX_MB", 250)
SELLER_MEDIA_TOTAL_MAX_BYTES = _env_megabytes("SELLER_MEDIA_TOTAL_MAX_MB", 1024)
try:
    PRODUCT_VIDEO_MAX_SECONDS = max(
        1, int(os.getenv("PRODUCT_VIDEO_MAX_SECONDS", "30"))
    )
except (TypeError, ValueError):
    PRODUCT_VIDEO_MAX_SECONDS = 30
MEDIA_REQUEST_OVERHEAD_BYTES = 1024 * 1024

MEDIA_KINDS = {
    "product_image": {
        "bucket": "products",
        "folder": "product-images",
        "extension": "jpg",
        "mime_type": "image/jpeg",
        "max_bytes": PRODUCT_IMAGE_MAX_BYTES,
        "dimensions": (900, 1200),
    },
    "shop_logo": {
        "bucket": "products",
        "folder": "shop-logos",
        "extension": "png",
        "mime_type": "image/png",
        "max_bytes": SHOP_LOGO_MAX_BYTES,
        "dimensions": (800, 800),
    },
    "product_video": {
        "bucket": "product-videos",
        "folder": "product-videos",
        "extension": "mp4",
        "mime_type": "video/mp4",
        "max_bytes": PRODUCT_VIDEO_MAX_BYTES,
        "max_seconds": PRODUCT_VIDEO_MAX_SECONDS,
    },
}


def _sha256_file(file_obj) -> str:
    digest = hashlib.sha256()
    file_obj.seek(0)
    while True:
        chunk = file_obj.read(256 * 1024)
        if not chunk:
            break
        digest.update(chunk)
    file_obj.seek(0)
    return digest.hexdigest()


def _jpeg_dimensions(data: bytes):
    if len(data) < 4 or not data.startswith(b"\xff\xd8\xff"):
        return None
    offset = 2
    sof_markers = {
        0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
        0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF,
    }
    while offset + 4 <= len(data):
        if data[offset] != 0xFF:
            offset += 1
            continue
        while offset < len(data) and data[offset] == 0xFF:
            offset += 1
        if offset >= len(data):
            return None
        marker = data[offset]
        offset += 1
        if marker in {0x01, 0xD8, 0xD9} or 0xD0 <= marker <= 0xD7:
            continue
        if offset + 2 > len(data):
            return None
        segment_length = int.from_bytes(data[offset:offset + 2], "big")
        if segment_length < 2 or offset + segment_length > len(data):
            return None
        if marker in sof_markers:
            if segment_length < 7:
                return None
            height = int.from_bytes(data[offset + 3:offset + 5], "big")
            width = int.from_bytes(data[offset + 5:offset + 7], "big")
            return width, height
        offset += segment_length
    return None


def _png_dimensions(data: bytes):
    signature = b"\x89PNG\r\n\x1a\n"
    if len(data) < 24 or not data.startswith(signature) or data[12:16] != b"IHDR":
        return None
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    return width, height


def _read_box_header(file_obj, offset: int, boundary: int):
    if offset < 0 or offset + 8 > boundary:
        return None
    file_obj.seek(offset)
    raw = file_obj.read(8)
    if len(raw) != 8:
        return None
    size = int.from_bytes(raw[:4], "big")
    box_type = raw[4:8]
    header_size = 8
    if size == 1:
        large = file_obj.read(8)
        if len(large) != 8:
            return None
        size = int.from_bytes(large, "big")
        header_size = 16
    elif size == 0:
        size = boundary - offset
    if size < header_size or offset + size > boundary:
        return None
    return size, box_type, header_size


def _mp4_duration_seconds(file_obj, file_size: int):
    moov = None
    offset = 0
    while offset + 8 <= file_size:
        header = _read_box_header(file_obj, offset, file_size)
        if not header:
            return None
        size, box_type, header_size = header
        if box_type == b"moov":
            moov = (offset + header_size, offset + size)
            break
        offset += size
    if not moov:
        return None

    offset, boundary = moov
    while offset + 8 <= boundary:
        header = _read_box_header(file_obj, offset, boundary)
        if not header:
            return None
        size, box_type, header_size = header
        if box_type == b"mvhd":
            file_obj.seek(offset + header_size)
            version_flags = file_obj.read(4)
            if len(version_flags) != 4:
                return None
            version = version_flags[0]
            if version == 0:
                raw = file_obj.read(16)
                if len(raw) != 16:
                    return None
                timescale = int.from_bytes(raw[8:12], "big")
                duration = int.from_bytes(raw[12:16], "big")
            elif version == 1:
                raw = file_obj.read(28)
                if len(raw) != 28:
                    return None
                timescale = int.from_bytes(raw[16:20], "big")
                duration = int.from_bytes(raw[20:28], "big")
            else:
                return None
            if timescale <= 0 or duration <= 0:
                return None
            return duration / timescale
        offset += size
    return None


def _is_mp4_container(file_obj, file_size: int) -> bool:
    offset = 0
    for _ in range(4):
        header = _read_box_header(file_obj, offset, file_size)
        if not header:
            return False
        size, box_type, _ = header
        if box_type == b"ftyp":
            return True
        offset += size
        if offset > min(file_size, 65536):
            break
    return False


def inspect_uploaded_media(file_obj, size_bytes: int, kind: str):
    config = MEDIA_KINDS[kind]
    metadata = {
        "mime_type": config["mime_type"],
        "sha256": None,
        "width": None,
        "height": None,
        "duration_seconds": None,
    }
    file_obj.seek(0)
    if kind == "product_image":
        data = file_obj.read(size_bytes)
        dimensions = _jpeg_dimensions(data)
        if dimensions != config["dimensions"]:
            return None, "Фото должно быть настоящим JPEG 900×1200"
        metadata["width"], metadata["height"] = dimensions
    elif kind == "shop_logo":
        data = file_obj.read(size_bytes)
        dimensions = _png_dimensions(data)
        if dimensions != config["dimensions"]:
            return None, "Логотип должен быть настоящим PNG 800×800"
        metadata["width"], metadata["height"] = dimensions
    elif kind == "product_video":
        if not _is_mp4_container(file_obj, size_bytes):
            return None, "Видео должно быть настоящим MP4-файлом"
        duration = _mp4_duration_seconds(file_obj, size_bytes)
        if duration is None:
            return None, "Не удалось проверить длительность MP4"
        if duration > config["max_seconds"] + 0.5:
            return None, f"Видео должно быть не длиннее {config['max_seconds']} секунд"
        metadata["duration_seconds"] = round(float(duration), 3)
    metadata["sha256"] = _sha256_file(file_obj)
    file_obj.seek(0)
    return metadata, None
