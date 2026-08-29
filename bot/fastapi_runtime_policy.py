"""Fail-closed runtime profiles for the DZ FastAPI cutover."""

from __future__ import annotations

import os
from dataclasses import dataclass


RUNTIME_PROFILE_ENV = "DZ_FASTAPI_RUNTIME_PROFILE"


@dataclass(frozen=True)
class FastAPIRuntimeProfile:
    name: str
    runtime_lifecycle_enabled: bool
    external_lifecycle_enabled: bool


_PROFILES = {
    "shadow": FastAPIRuntimeProfile(
        name="shadow",
        runtime_lifecycle_enabled=False,
        external_lifecycle_enabled=False,
    ),
    "workers": FastAPIRuntimeProfile(
        name="workers",
        runtime_lifecycle_enabled=True,
        external_lifecycle_enabled=False,
    ),
    "production": FastAPIRuntimeProfile(
        name="production",
        runtime_lifecycle_enabled=True,
        external_lifecycle_enabled=True,
    ),
}


def resolve_fastapi_runtime_profile(
    raw: str | None = None,
    *,
    production_authority: bool = False,
) -> FastAPIRuntimeProfile:
    value = (
        str(raw if raw is not None else os.getenv(RUNTIME_PROFILE_ENV, "shadow"))
        .strip()
        .lower()
        or "shadow"
    )
    profile = _PROFILES.get(value)
    if profile is None:
        allowed = ", ".join(sorted(_PROFILES))
        raise RuntimeError(
            f"{RUNTIME_PROFILE_ENV} must be one of: {allowed}; got {value!r}"
        )
    if profile.external_lifecycle_enabled and not bool(production_authority):
        raise RuntimeError(
            "FastAPI production authority is disabled in code; "
            "external lifecycle cannot be enabled by environment alone"
        )
    return profile
