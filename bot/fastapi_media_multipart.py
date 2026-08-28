"""Bounded stdlib multipart reader for DZ FastAPI media uploads.

No python-multipart dependency is used during the migration; this reader accepts
exactly one form-data file part and streams the request through spooled files.
"""

from __future__ import annotations

import tempfile
from email import policy
from email.parser import BytesParser

from fastapi import Request

class MultipartUploadError(RuntimeError):
    def __init__(self, status: int, message: str, *, code: str | None = None):
        super().__init__(message)
        self.status = int(status)
        self.message = str(message)
        self.code = code


def _normalized_content_type(value: str) -> str:
    return str(value or "").split(";", 1)[0].strip().lower()


def _multipart_boundary(content_type: str) -> bytes | None:
    raw = str(content_type or "")
    if not raw.lower().startswith("multipart/form-data"):
        return None
    for part in raw.split(";")[1:]:
        key, sep, value = part.strip().partition("=")
        if sep and key.strip().lower() == "boundary":
            value = value.strip().strip('"')
            if 1 <= len(value) <= 200 and all(32 <= ord(ch) < 127 for ch in value):
                return value.encode("ascii")
    return None


async def _read_single_multipart_file(
    request: Request,
    *,
    max_file_bytes: int,
    max_body_bytes: int,
):
    boundary = _multipart_boundary(request.headers.get("Content-Type", ""))
    if not boundary:
        raise MultipartUploadError(415, "Multipart upload required")

    raw_length = request.headers.get("Content-Length")
    if raw_length:
        try:
            if int(raw_length) > int(max_body_bytes):
                raise MultipartUploadError(413, "File is too large")
        except ValueError:
            raise MultipartUploadError(400, "Invalid Content-Length")

    raw_spool = tempfile.SpooledTemporaryFile(max_size=4 * 1024 * 1024, mode="w+b")
    total = 0
    try:
        async for chunk in request.stream():
            if not chunk:
                continue
            total += len(chunk)
            if total > max_body_bytes:
                raise MultipartUploadError(413, "File is too large")
            raw_spool.write(chunk)
        raw_spool.seek(0)

        expected_first = b"--" + boundary + b"\r\n"
        first = raw_spool.read(len(expected_first))
        if first != expected_first:
            raise MultipartUploadError(400, "Exactly one file is required")

        header_bytes = bytearray()
        while True:
            line = raw_spool.readline(8193)
            if not line or len(line) > 8192:
                raise MultipartUploadError(400, "Invalid multipart headers")
            if line == b"\r\n":
                break
            header_bytes.extend(line)
            if len(header_bytes) > 64 * 1024:
                raise MultipartUploadError(400, "Invalid multipart headers")
        message = BytesParser(policy=policy.default).parsebytes(bytes(header_bytes) + b"\r\n")
        disposition = message.get_content_disposition()
        field_name = message.get_param("name", header="content-disposition")
        filename = message.get_filename()
        if disposition != "form-data" or field_name != "file" or not filename:
            raise MultipartUploadError(400, "Exactly one file is required")
        declared_mime = _normalized_content_type(message.get("Content-Type", ""))

        marker = b"\r\n--" + boundary
        file_spool = tempfile.SpooledTemporaryFile(max_size=4 * 1024 * 1024, mode="w+b")
        size_bytes = 0
        pending = b""
        try:
            while True:
                chunk = raw_spool.read(256 * 1024)
                if not chunk:
                    raise MultipartUploadError(400, "Invalid multipart body")
                data = pending + chunk
                while True:
                    index = data.find(marker)
                    if index < 0:
                        keep = min(len(data), len(marker) + 4)
                        emit = data[:-keep] if keep else data
                        if emit:
                            size_bytes += len(emit)
                            if size_bytes > max_file_bytes:
                                raise MultipartUploadError(413, "File is too large")
                            file_spool.write(emit)
                        pending = data[-keep:] if keep else b""
                        break
                    suffix = data[index + len(marker):]
                    while len(suffix) < 4:
                        more = raw_spool.read(4 - len(suffix))
                        if not more:
                            break
                        data += more
                        suffix = data[index + len(marker):]
                    if suffix.startswith(b"--") or suffix.startswith(b"\r\n"):
                        file_bytes = data[:index]
                        if file_bytes:
                            size_bytes += len(file_bytes)
                            if size_bytes > max_file_bytes:
                                raise MultipartUploadError(413, "File is too large")
                            file_spool.write(file_bytes)
                        if suffix.startswith(b"\r\n"):
                            raise MultipartUploadError(400, "Only one file part is allowed")
                        trailing = suffix[2:]
                        trailing += raw_spool.read()
                        if trailing not in {b"", b"\r\n"}:
                            raise MultipartUploadError(400, "Only one file part is allowed")
                        if size_bytes <= 0:
                            raise MultipartUploadError(400, "Empty file")
                        file_spool.seek(0)
                        return file_spool, size_bytes, declared_mime
                    # false boundary-like bytes inside the file
                    safe_end = index + len(marker)
                    emit = data[:safe_end]
                    size_bytes += len(emit)
                    if size_bytes > max_file_bytes:
                        raise MultipartUploadError(413, "File is too large")
                    file_spool.write(emit)
                    data = data[safe_end:]
        except Exception:
            file_spool.close()
            raise
    finally:
        raw_spool.close()

