from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = json.loads((ROOT / "tooling/api-contract-surface.json").read_text(encoding="utf-8"))
OPENAPI = json.loads((ROOT / "openapi/dz-api-safe.openapi.json").read_text(encoding="utf-8"))


def _spec_operations() -> set[str]:
    result: set[str] = set()
    for path, path_item in OPENAPI["paths"].items():
        for method, operation in path_item.items():
            if method.lower() not in {"get", "post", "put", "patch", "delete", "head"}:
                continue
            assert operation["x-dz-schemathesis-allowed"] is True
            result.add(f"{method.upper()} {path}")
    return result


def test_openapi_safe_surface_matches_manifest_allowlist():
    assert OPENAPI["openapi"] == "3.1.0"
    assert OPENAPI["info"]["version"] == "5.2.0"
    assert OPENAPI["x-dz-production-fuzzing"] is False
    assert OPENAPI["x-dz-execution-policy"] == "local_fake_only"
    assert _spec_operations() == set(MANIFEST["schemathesis_allowed"])
    assert len(_spec_operations()) == 8


def test_openapi_safe_surface_excludes_mutations_and_webhooks():
    contracted = _spec_operations()
    assert contracted.isdisjoint(set(MANIFEST["risk_groups"]["mutation"]))
    assert contracted.isdisjoint(set(MANIFEST["risk_groups"]["webhook"]))
    assert set(MANIFEST["risk_groups"]["webhook"]) == {
        "POST /payments/platega/callback",
        "POST /telegram/dz-seller/webhook",
    }


def test_openapi_server_is_loopback_only():
    assert OPENAPI["servers"] == [
        {
            "url": "http://127.0.0.1:8080",
            "description": "Local fake-backed contract harness only",
        }
    ]
    serialized = json.dumps(OPENAPI, ensure_ascii=False).lower()
    for forbidden in (
        "nevo-api.twc1.net",
        "partizan005-sella",
        "sella-chi.vercel.app",
        "supabase.co",
    ):
        assert forbidden not in serialized


def test_public_safe_reads_do_not_claim_telegram_header_auth():
    for path in ("/public-catalog", "/public/home"):
        operation = OPENAPI["paths"][path]["get"]
        assert operation["x-dz-risk"] == "public_read"
        assert "security" not in operation

    security_schemes = OPENAPI.get("components", {}).get("securitySchemes", {})
    assert "TelegramInitDataHeader" not in security_schemes


def test_seller_products_contract_matches_current_unpaginated_runtime_shape():
    request_schema = OPENAPI["components"]["schemas"]["SellerProductsRequest"]
    request_properties = request_schema["properties"]
    assert "init_data" in request_properties
    assert "limit" not in request_properties
    assert "offset" not in request_properties

    response_schema = OPENAPI["components"]["schemas"]["SellerProductsResponse"]
    assert set(response_schema["required"]) == {"ok", "products", "variants"}
    assert "seller_id" not in response_schema["properties"]
    assert response_schema["properties"]["products"]["type"] == "array"
    assert response_schema["properties"]["variants"]["type"] == "array"



def test_auth_read_contract_documents_bad_json_and_body_middleware_rejections():
    for path in (
        "/session-context",
        "/verify-seller",
        "/seller-products",
    ):
        responses = OPENAPI["paths"][path]["post"]["responses"]
        assert {"400", "411", "413"}.issubset(set(responses))
        assert (
            responses["400"]["$ref"]
            == "#/components/responses/GenericErrorResponse"
        )
        assert (
            responses["411"]["$ref"]
            == "#/components/responses/GenericErrorResponse"
        )
        assert (
            responses["413"]["$ref"]
            == "#/components/responses/GenericErrorResponse"
        )


def test_seller_id_hint_contract_rejects_float_boolean_array_and_object_types():
    for schema_name in ("SellerReadRequest", "SellerProductsRequest"):
        schema = OPENAPI["components"]["schemas"][schema_name]
        seller_id = schema["properties"]["seller_id"]

        allowed_types = {
            item["type"]
            for item in seller_id["anyOf"]
        }

        assert allowed_types == {"string", "integer", "null"}
        assert "number" not in allowed_types
        assert "boolean" not in allowed_types
        assert "array" not in allowed_types
        assert "object" not in allowed_types

def test_manifest_canonical_counts_and_tombstones_are_fixed():
    assert MANIFEST["counts"] == {
        "canonical_literal_operations": 43,
        "dynamic_webhook_operations": 2,
        "canonical_operations_total": 45,
        "middleware_tombstones": 3,
        "schemathesis_allowed": 8,
    }
    assert len(set(MANIFEST["canonical_operations"])) == 45
    assert MANIFEST["runtime"]["entrypoint"] == "bot/api_server.py"
    assert MANIFEST["runtime"]["excluded_runtime"] == "bot/bot_service.py"
    assert MANIFEST["middleware_tombstones"] == [
        {"path": "/subscription-invoice", "status": 410},
        {"path": "/subscription-status", "status": 410},
        {"path": "/subscription-renewal", "status": 410},
    ]


def test_risk_groups_partition_every_canonical_operation_once():
    canonical = set(MANIFEST["canonical_operations"])
    seen: set[str] = set()
    for operations in MANIFEST["risk_groups"].values():
        current = set(operations)
        assert seen.isdisjoint(current)
        seen |= current
    assert seen == canonical
