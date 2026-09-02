from __future__ import annotations

import re
import urllib.parse


MAX_PREVIEW_URL_LENGTH = 2048
DZ_VERCEL_TEAM_SUFFIX = "-partizan005s-projects.vercel.app"
DZ_PREVIEW_PREFIX = "sella-"
DZ_NON_PREVIEW_HOSTS = frozenset(
    {
        "sella-chi.vercel.app",
        "sella-partizan005s-projects.vercel.app",
        "sella-git-main-partizan005s-projects.vercel.app",
    }
)
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")
_HOST_MIDDLE = re.compile(r"[a-z0-9-]+")


class PreviewGateError(ValueError):
    pass


def is_dz_preview_hostname(hostname: str) -> bool:
    host = str(hostname or "").strip().lower()
    if not host or host.endswith(".") or host in DZ_NON_PREVIEW_HOSTS:
        return False
    if not host.startswith(DZ_PREVIEW_PREFIX):
        return False
    if not host.endswith(DZ_VERCEL_TEAM_SUFFIX):
        return False

    middle = host[len(DZ_PREVIEW_PREFIX) : -len(DZ_VERCEL_TEAM_SUFFIX)]
    return bool(middle) and _HOST_MIDDLE.fullmatch(middle) is not None


def _split_https_preview_url(raw: str) -> urllib.parse.SplitResult:
    try:
        parsed = urllib.parse.urlsplit(raw)
        explicit_port = parsed.port
    except ValueError as error:
        raise PreviewGateError("Invalid preview URL") from error

    if parsed.scheme != "https":
        raise PreviewGateError("Invalid preview URL")
    if parsed.username is not None or parsed.password is not None:
        raise PreviewGateError("Invalid preview URL")
    if explicit_port is not None:
        raise PreviewGateError("Invalid preview URL")
    if not is_dz_preview_hostname(parsed.hostname or ""):
        raise PreviewGateError("Invalid preview URL")

    return parsed


def validate_preview_share_url(raw_url: str) -> str:
    source = str(raw_url or "")
    if len(source) > MAX_PREVIEW_URL_LENGTH or _CONTROL_CHARS.search(source):
        raise PreviewGateError("Invalid preview URL")

    raw = source.strip()
    if not raw:
        raise PreviewGateError("Invalid preview URL")

    parsed = _split_https_preview_url(raw)
    if parsed.fragment:
        raise PreviewGateError("Invalid preview URL")

    pairs = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
    share_values = [value for key, value in pairs if key == "_vercel_share"]
    if len(share_values) != 1 or not share_values[0].strip():
        raise PreviewGateError("Invalid preview URL")

    return raw


def is_allowed_dz_preview_origin(origin: str) -> bool:
    source = str(origin or "")
    if len(source) > MAX_PREVIEW_URL_LENGTH or _CONTROL_CHARS.search(source):
        return False

    raw = source.strip()
    if not raw:
        return False

    try:
        parsed = _split_https_preview_url(raw)
    except PreviewGateError:
        return False

    return parsed.path == "" and parsed.query == "" and parsed.fragment == ""


def extract_preview_url_from_command(text: str) -> str:
    parts = str(text or "").strip().split(maxsplit=1)
    if not parts:
        return ""

    command = parts[0].split("@", 1)[0].lower()
    if command != "/preview" or len(parts) != 2:
        return ""

    return parts[1].strip()


def is_preview_command_authorized(
    *,
    actor_id,
    chat_id,
    chat_type,
    is_forwarded: bool,
    admin_chat_id,
) -> bool:
    admin = str(admin_chat_id or "").strip()
    return bool(admin) and (
        str(actor_id or "").strip() == admin
        and str(chat_id or "").strip() == admin
        and str(chat_type or "").strip().lower() == "private"
        and is_forwarded is False
    )
