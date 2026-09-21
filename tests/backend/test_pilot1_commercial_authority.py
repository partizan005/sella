from __future__ import annotations

import pytest

from bot.fastapi_admin_mutation_service import (
    AdminMutationError,
    _normalize_plan_access_days,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [(None, 365), ("", 365), (30, 30), ("90", 90), (365, 365)],
)
def test_control_plane_manual_plan_duration_is_server_validated(value, expected):
    assert _normalize_plan_access_days(value) == expected


@pytest.mark.parametrize("value", [0, -1, 3661, "bad"])
def test_control_plane_manual_plan_duration_rejects_invalid_values(value):
    with pytest.raises(AdminMutationError, match="Invalid access_days"):
        _normalize_plan_access_days(value)
