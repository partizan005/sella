# NEVO Security Stage 11 — Audited dependency lock

Date: 2026-07-29

## Runtime

- Python: 3.11
- API version: 3C.19.0

## Direct dependencies

- aiogram==3.29.1
- pydantic==2.8.2
- supabase==2.9.1
- httpx==0.27.0
- aiohttp==3.14.1

## Controls

- requirements.in contains the reviewed direct dependencies.
- requirements.txt is the full production dependency lock generated in a clean Python 3.11 environment.
- requirements.lock.sha256 protects the committed lock file against unnoticed modification.
- scripts/dependency_lock_check.py verifies exact pins, direct-package versions, duplicates, and the lock-file SHA-256.
- pip check passed.
- NEVO imports passed.
- Python compilation passed.
- Security regression passed.
- pip-audit found no known vulnerabilities in the final lock.

## Database impact

No SQL or Supabase schema changes.
- The regression checker accepts API 3C.18.0 and newer instead of freezing the previous exact API version.
## Superseded runtime detail

Stage 12.3.1 extended the production lock for the Timeweb-generated Python builder and raised Pydantic to `2.13.4`. The current source of truth is `requirements.in`, `requirements.txt`, and `requirements.lock.sha256`.
