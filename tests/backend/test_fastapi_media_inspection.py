from io import BytesIO

from bot.fastapi_media_inspection import inspect_uploaded_media


def jpeg(width=900, height=1200):
    return (
        b"\xff\xd8\xff\xc0"
        + (17).to_bytes(2, "big")
        + b"\x08"
        + height.to_bytes(2, "big")
        + width.to_bytes(2, "big")
        + b"\x03"
        + b"\x01\x11\x00\x02\x11\x00\x03\x11\x00"
        + b"\xff\xd9"
    )


def png(width=800, height=800):
    return (
        b"\x89PNG\r\n\x1a\n"
        + (13).to_bytes(4, "big")
        + b"IHDR"
        + width.to_bytes(4, "big")
        + height.to_bytes(4, "big")
        + b"\x08\x06\x00\x00\x00"
    )


def mp4(duration_seconds=30):
    ftyp = (16).to_bytes(4, "big") + b"ftyp" + b"isom\x00\x00\x02\x00"
    timescale = 1000
    duration = int(duration_seconds * timescale)
    mvhd_payload = (
        b"\x00\x00\x00\x00"
        + b"\x00\x00\x00\x00"  # creation
        + b"\x00\x00\x00\x00"  # modification
        + timescale.to_bytes(4, "big")
        + duration.to_bytes(4, "big")
    )
    mvhd = (8 + len(mvhd_payload)).to_bytes(4, "big") + b"mvhd" + mvhd_payload
    moov = (8 + len(mvhd)).to_bytes(4, "big") + b"moov" + mvhd
    return ftyp + moov


def test_product_image_requires_real_jpeg_900x1200_and_sha256():
    data = jpeg()
    metadata, error = inspect_uploaded_media(BytesIO(data), len(data), "product_image")
    assert error is None
    assert metadata["width"] == 900
    assert metadata["height"] == 1200
    assert len(metadata["sha256"]) == 64


def test_product_image_rejects_wrong_shape_even_with_jpeg_signature():
    data = jpeg(width=901)
    metadata, error = inspect_uploaded_media(BytesIO(data), len(data), "product_image")
    assert metadata is None
    assert "JPEG 900×1200" in error


def test_shop_logo_requires_real_png_800x800():
    data = png()
    metadata, error = inspect_uploaded_media(BytesIO(data), len(data), "shop_logo")
    assert error is None
    assert (metadata["width"], metadata["height"]) == (800, 800)


def test_product_video_requires_mp4_and_rejects_more_than_30_seconds():
    good = mp4(30)
    metadata, error = inspect_uploaded_media(BytesIO(good), len(good), "product_video")
    assert error is None
    assert metadata["duration_seconds"] == 30.0

    bad = mp4(31)
    metadata, error = inspect_uploaded_media(BytesIO(bad), len(bad), "product_video")
    assert metadata is None
    assert "30" in error
