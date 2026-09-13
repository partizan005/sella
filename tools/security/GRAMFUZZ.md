# GramFuzz security tooling

GramFuzz is included as pinned security tooling for authorized testing of DZ Telegram bots and Mini Apps.

- Upstream: https://github.com/kiurakku/GramFuzz
- Pinned commit: `a95d2fdd58010a7d97b3c0e69ce57ec6f8311118`
- Location: `tools/security/gramfuzz`
- Scope: security testing only; it is not part of the DZ application runtime or production deploy.

## Guardrails

- Use only against DZ systems we own or environments we are explicitly authorized to test.
- Prefer local/staging first. Do not run active attack/fuzzing phases against production without explicit approval.
- Treat findings as leads, not automatic truth. Manually verify security findings before changing code or severity.
- Do not add GramFuzz to default CI or GitHub Actions without a separate review because active fuzzing is not suitable for every push.
- Keep the submodule pinned. Review upstream changes before updating the commit.

## Setup

```bash
git submodule update --init --recursive tools/security/gramfuzz
```

Build from inside the submodule when a security stage needs it:

```bash
cd tools/security/gramfuzz
go build -o gramfuzz ./cmd/gramfuzz
```

See the upstream README and LICENSE before use. The upstream LICENSE contains an ethical-use restriction in addition to MIT text.
