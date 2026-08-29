#!/usr/bin/env python3
"""Guard FastAPI F6.2C media-mutation parity without permitting cutover."""
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SERVER=ROOT/'bot/fastapi_server.py'
INSPECTION=ROOT/'bot/fastapi_media_inspection.py'
SERVICE=ROOT/'bot/fastapi_media_service.py'
TRANSPORT=ROOT/'bot/fastapi_media_mutations.py'
MULTIPART=ROOT/'bot/fastapi_media_multipart.py'
STATUS=ROOT/'tooling/fastapi-migration-status.json'
SURFACE=ROOT/'tooling/api-contract-surface.json'
def require(condition,message):
    if not condition: raise SystemExit(f'FASTAPI_F62C_REGRESSION: {message}')
def text(path): return path.read_text(encoding='utf-8')
server=text(SERVER); inspection=text(INSPECTION); service=text(SERVICE); transport=text(TRANSPORT); multipart=text(MULTIPART); http_layer=transport+'\n'+multipart
status=json.loads(text(STATUS)); surface=json.loads(text(SURFACE))
for name,source in (('inspection',inspection),('service',service),('transport',transport)):
    require('from aiohttp' not in source and 'import aiohttp' not in source,f'{name} imported aiohttp')
    require('from bot.api' not in source and 'import bot.api' not in source,f'{name} imported legacy api.py')
require('FASTAPI_FOUNDATION_VERSION = "FAPI.6.2C"' in server,'foundation version drifted')
require('MIGRATION_PHASE = "media-mutations"' in server,'migration phase drifted')
require('NATIVE_ROUTE_COUNT = 41' in server,'native route count drifted')
require('PRODUCTION_AUTHORITY = False' in server,'production authority enabled prematurely')
require('register_fastapi_media_mutations' in server,'media registrar not mounted')
for path in ('/media/upload','/media/delete'):
    require(f'"{path}"' in transport,f'native media route missing: {path}')
require('JPEG 900×1200' in inspection,'JPEG exact-shape validation missing')
require('PNG 800×800' in inspection,'PNG exact-shape validation missing')
require('_is_mp4_container' in inspection and '_mp4_duration_seconds' in inspection,'MP4 validation missing')
require('_sha256_file' in inspection,'media fingerprinting missing')
require('request.stream()' in http_layer,'media body is not streamed')
require('SpooledTemporaryFile' in http_layer,'bounded spooling missing')
require('max_file_bytes' in transport and 'max_body_bytes' in transport,'media request bounds missing')
require('media-minute:' in transport and 'max_calls=20' in transport and 'window=60' in transport,'minute upload rate limit drifted')
require('media-hour:' in transport and 'max_calls=120' in transport and 'window=3600' in transport,'hour upload rate limit drifted')
require('media-delete:' in transport and 'max_calls=30' in transport,'delete rate limit drifted')
require('resolve_seller_for_user_sync' in service,'seller ownership is not server-authoritative')
require('required=True' in service,'required media audit missing')
require('nevo_register_media_asset' in service,'atomic media quota RPC missing')
require('MEDIA_DAILY_LIMIT' in service and 'MEDIA_TOTAL_LIMIT' in service,'media quota mapping missing')
require('_media_url_is_referenced_sync' in service,'delete reference guard missing')
require('remove_storage_object' in transport,'storage cleanup path missing')
canonical=set(surface.get('canonical_operations') or []); native=set(status.get('native_operations') or [])
require(len(canonical)==45,'canonical operation inventory drifted')
require(len(native)==41,f'expected 41 native operations, got {len(native)}')
require(native<=canonical,f'non-canonical native operation declared: {sorted(native-canonical)}')
for operation in ('POST /media/upload','POST /media/delete'):
    require(operation in native,f'migration status missing {operation}')
for operation in ('POST /control/home/banners/save','POST /control/media/upload','POST /generate-description','POST /seller-action'):
    require(operation not in native,f'unmigrated operation declared native: {operation}')
require(status.get('stage')=='FastAPI F6.2C','migration status stage drifted')
require(status.get('production_authority') is False,'status enabled production authority')
policy=status.get('policy') or {}
require(policy.get('production_cutover_requires_full_parity') is True,'full-parity cutover gate removed')
require(policy.get('unmigrated_routes_fail_closed') is True,'fail-closed route policy removed')
core=status.get('core_policy') or {}
for key in ('media_mutation_surface_native','media_binary_integrity_preserved','media_seller_ownership_rechecked','media_required_audit_preserved','media_quota_rpc_authority_preserved','media_delete_reference_guard_preserved','media_storage_cleanup_on_registration_failure','media_multipart_stream_bounded'):
    require(core.get(key) is True,f'core policy missing: {key}')
print('FASTAPI_F62C_REGRESSION_OK native=41/45 production_authority=false')
