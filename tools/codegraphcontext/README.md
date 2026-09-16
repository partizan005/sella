# DZ CodeGraphContext tooling

This directory adds CodeGraphContext (CGC) as a **developer-only** code intelligence tool for DZ.
It is not an application dependency and must not be copied into the production runtime image.

## Pin

- Package: `codegraphcontext==0.6.13`
- Upstream: https://github.com/CodeGraphContext/CodeGraphContext
- Audited upstream release commit: `2ef71b05a2ad1c5fd644c3ba52d77b502adaf1cf`

The package version is pinned deliberately. Upgrading CGC is a separate reviewed tooling change.

## DZ defaults

The wrapper `cgc.sh` applies conservative defaults:

- `DEFAULT_DATABASE=ladybugdb` — embedded/local graph, no Neo4j or external database required.
- `CGC_EMBEDDED_BUFFER_POOL_MB=512` — bounded memory instead of the upstream multi-GB default.
- `ENABLE_AUTO_WATCH=false` — no background watcher unless explicitly enabled.

All of them can be overridden with environment variables for a specific run.

## Install

From the repository root:

```bash
bash tools/codegraphcontext/setup.sh
```

The installer creates `tools/codegraphcontext/.venv/` (already covered by the repository's `.venv/` ignore rule) and installs only the pinned CGC package into that isolated virtual environment.

## Index DZ

```bash
bash tools/codegraphcontext/cgc.sh index .
```

Re-index only when useful. Do not add automatic indexing to GitHub Actions.

Useful examples:

```bash
bash tools/codegraphcontext/cgc.sh doctor
bash tools/codegraphcontext/cgc.sh find function
bash tools/codegraphcontext/cgc.sh analyze complexity
bash tools/codegraphcontext/cgc.sh list
```

Use `bash tools/codegraphcontext/cgc.sh --help` for the current upstream command set.

## MCP / Work / Codex

CGC exposes a local stdio MCP server:

```bash
bash tools/codegraphcontext/cgc.sh mcp start
```

Configure the coding environment to launch that command with the DZ repository as its working directory. Keep the MCP connection local to the development/work environment; it is not a production service.

After MCP activation, index the repository once and verify that graph queries can resolve real DZ symbols/call chains before relying on it for architecture decisions.

## Safety and scope

- Never run CGC as part of DZ production startup or deploy.
- No Supabase, Timeweb, payment, auth, RLS, or application configuration is changed by this tooling.
- Do not commit CGC virtual environments, generated graph databases, caches, or local MCP client settings.
- Do not enable `watch` by default; use it only during an active development session.
- Treat graph results as navigation/analysis aids. Source code and current runtime behavior remain authoritative.
- Do not add heavy GitHub Actions merely to exercise CGC; use Work/local verification first.

## Removal

Delete `tools/codegraphcontext/.venv/` to remove the local package installation. Removing this tooling directory from the branch removes the repository integration; no production state is affected.
