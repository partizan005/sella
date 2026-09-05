from __future__ import annotations

import argparse
import json
import pathlib
import sys


ROOT = pathlib.Path(__file__).resolve().parents[1]
OWNERSHIP_PATH = ROOT / "tooling" / "ci1-coverage-ownership.json"


def _top_level_block(text: str, key: str) -> list[str]:
    lines = text.splitlines()
    start = None
    needle = f"{key}:"
    for index, line in enumerate(lines):
        if line.strip() == needle and not line.startswith((" ", "\t")):
            start = index + 1
            break
    if start is None:
        return []
    block: list[str] = []
    for line in lines[start:]:
        if line.strip() and not line.startswith((" ", "\t")):
            break
        block.append(line)
    return block


def _direct_keys(block: list[str]) -> set[str]:
    keys: set[str] = set()
    for line in block:
        if not line.startswith("  ") or line.startswith("    "):
            continue
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        keys.add(stripped.split(":", 1)[0].strip())
    return keys


def automatic_triggers(text: str) -> set[str]:
    return _direct_keys(_top_level_block(text, "on"))


def validate_canonical(text: str) -> list[str]:
    failures: list[str] = []
    triggers = automatic_triggers(text)
    on_block = "\n".join(_top_level_block(text, "on"))

    if "name: DZ CI Required" not in text:
        failures.append("canonical workflow name must be DZ CI Required")
    if "pull_request" not in triggers:
        failures.append("canonical workflow must run on pull_request")
    if "workflow_dispatch" not in triggers:
        failures.append("canonical workflow must expose workflow_dispatch")
    if "push" in triggers:
        failures.append("canonical workflow must not have an automatic push trigger")
    if "pull_request" in triggers and "main" not in on_block:
        failures.append("canonical pull_request trigger must target main")
    if "paths:" in on_block or "paths-ignore:" in on_block:
        failures.append("canonical required workflow must not use workflow-level path filters")

    job_keys = _direct_keys(_top_level_block(text, "jobs"))
    if job_keys != {"required"}:
        failures.append(f"canonical workflow must contain only jobs.required, found: {sorted(job_keys)}")
    if "required:" not in text or "name: DZ CI Required" not in text:
        failures.append("canonical required job must have stable name DZ CI Required")
    if "concurrency:" not in text or "cancel-in-progress: true" not in text:
        failures.append("canonical workflow must cancel superseded PR runs")
    if "id: scope" not in text:
        failures.append("canonical workflow must expose the scope step as id: scope")
    if "steps.scope.outputs.backend" not in text:
        failures.append("canonical workflow must condition backend phase on scope output")
    if "steps.scope.outputs.frontend" not in text:
        failures.append("canonical workflow must condition frontend phase on scope output")
    if "chromium-mobile" not in text or "webkit-iphone" not in text:
        failures.append("canonical frontend phase must cover chromium-mobile and webkit-iphone")

    browser_install = "npx playwright install --with-deps chromium webkit"
    if text.count(browser_install) != 1:
        failures.append("canonical workflow must own exactly one combined browser install")
    if "python scripts/ci1_workflow_contract.py" not in text:
        failures.append("canonical workflow must self-test the CI-1 topology contract")
    return failures


def validate_historical(text: str) -> list[str]:
    failures: list[str] = []
    triggers = automatic_triggers(text)
    if "workflow_dispatch" not in triggers:
        failures.append("historical workflow must retain workflow_dispatch manual execution")
    automatic = sorted(triggers.intersection({"push", "pull_request", "schedule", "pull_request_target"}))
    if automatic:
        failures.append(f"historical workflow must not retain automatic triggers: {automatic}")

    for line in text.splitlines():
        if not line.startswith("    if:") or line.startswith("      "):
            continue
        condition = line.strip()
        if any(token in condition for token in ("github.event_name", "github.event.head_commit", "github.ref")):
            failures.append(
                "historical job event guard can skip workflow_dispatch manual execution: "
                + condition
            )
    return failures


def validate_inventory(root: pathlib.Path, ownership: dict) -> list[str]:
    failures: list[str] = []
    canonical = ownership.get("canonical_workflow")
    historical = ownership.get("historical_workflows", {})
    expected = {canonical, *historical.keys()} if canonical else set(historical.keys())
    actual = {
        path.relative_to(root).as_posix()
        for path in (root / ".github" / "workflows").glob("*.yml")
    }
    if actual != expected:
        missing = sorted(expected - actual)
        unowned = sorted(actual - expected)
        if missing:
            failures.append(f"ownership inventory references missing workflows: {missing}")
        if unowned:
            failures.append(f"workflow files are missing CI-1 ownership: {unowned}")
    return failures


def _load_ownership(root: pathlib.Path) -> dict:
    return json.loads((root / "tooling" / "ci1-coverage-ownership.json").read_text(encoding="utf-8"))


def run_contract(root: pathlib.Path, *, canonical_only: bool, historical_only: bool) -> list[str]:
    ownership = _load_ownership(root)
    failures = validate_inventory(root, ownership)
    canonical_path = root / ownership["canonical_workflow"]

    if not historical_only:
        failures.extend(
            f"{ownership['canonical_workflow']}: {failure}"
            for failure in validate_canonical(canonical_path.read_text(encoding="utf-8"))
        )

    if not canonical_only:
        for relative in sorted(ownership["historical_workflows"]):
            text = (root / relative).read_text(encoding="utf-8")
            failures.extend(
                f"{relative}: {failure}"
                for failure in validate_historical(text)
            )
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="DZ CI-1 workflow topology contract")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--canonical-only", action="store_true")
    group.add_argument("--historical-only", action="store_true")
    args = parser.parse_args(argv)

    failures = run_contract(
        ROOT,
        canonical_only=args.canonical_only,
        historical_only=args.historical_only,
    )
    if failures:
        print("CI1_WORKFLOW_CONTRACT_FAIL", file=sys.stderr)
        for failure in failures:
            print(f"- {failure}", file=sys.stderr)
        return 1
    print("CI1_WORKFLOW_CONTRACT_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
