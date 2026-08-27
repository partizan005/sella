param(
    [switch]$KeepReport
)

$ErrorActionPreference = "Stop"

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

$Requirements = Join-Path $Root "requirements-lint.txt"
$Config = Join-Path $Root "ruff.toml"
$Work = Join-Path $env:TEMP "dz-tooling-4-1-ruff-baseline"
$Venv = Join-Path $Work "venv"
$Py = Join-Path $Venv "Scripts\python.exe"
$Ruff = Join-Path $Venv "Scripts\ruff.exe"
$Report = Join-Path $Work "ruff.json"

if (-not (Test-Path $Requirements)) {
    throw "Missing requirements-lint.txt"
}
if (-not (Test-Path $Config)) {
    throw "Missing ruff.toml"
}

if (Test-Path $Work) {
    Remove-Item $Work -Recurse -Force
}
New-Item -ItemType Directory -Path $Work -Force | Out-Null

Write-Host ""
Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "DZ TOOLING 4.1 - RUFF CORRECTNESS BASELINE" -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan

Write-Host ""
Write-Host "[1/3] Installing pinned Ruff in isolated venv..." -ForegroundColor Cyan
python -m venv $Venv
if ($LASTEXITCODE -ne 0) {
    throw "Could not create isolated Ruff venv"
}

& $Py -m pip install --disable-pip-version-check -r $Requirements
if ($LASTEXITCODE -ne 0) {
    throw "Could not install pinned Ruff tooling"
}

if (-not (Test-Path $Ruff)) {
    throw "ruff.exe was not installed"
}

$Version = (& $Ruff --version 2>&1 | Out-String).Trim()
if ($Version -ne "ruff 0.16.4") {
    throw "Unexpected Ruff version: $Version"
}
Write-Host "[OK] $Version" -ForegroundColor Green

Write-Host ""
Write-Host "[2/3] Scanning bot / scripts / tests/backend..." -ForegroundColor Cyan

& $Ruff check `
    --config $Config `
    --output-format json `
    --output-file $Report `
    --exit-zero `
    bot scripts tests/backend

if ($LASTEXITCODE -ne 0) {
    throw "Ruff failed operationally with exit code $LASTEXITCODE"
}
if (-not (Test-Path $Report)) {
    throw "Ruff did not produce a JSON report"
}

Write-Host ""
Write-Host "[3/3] Safe baseline summary..." -ForegroundColor Cyan

$SummaryScript = @'
import json
import sys
from collections import Counter
from pathlib import Path

root = Path(sys.argv[1]).resolve()
report = Path(sys.argv[2])

with report.open("r", encoding="utf-8-sig") as fh:
    data = json.load(fh)

if not isinstance(data, list):
    raise SystemExit("Ruff JSON report is not a list")

findings = []
for item in data:
    if not isinstance(item, dict):
        continue
    code = str(item.get("code") or "UNKNOWN")
    filename = str(item.get("filename") or "unknown")
    try:
        path = Path(filename).resolve().relative_to(root).as_posix()
    except Exception:
        path = filename.replace("\\", "/")
    location = item.get("location") or {}
    row = int(location.get("row") or 0) if isinstance(location, dict) else 0
    column = int(location.get("column") or 0) if isinstance(location, dict) else 0
    message = str(item.get("message") or "").replace("\n", " ")[:180]
    findings.append((code, path, row, column, message))

codes = Counter(code for code, *_ in findings)
prefixes = Counter(code[:2] if code.startswith("E") else code[:1] for code, *_ in findings)
areas = Counter()
for _, path, *_ in findings:
    first = path.split("/", 1)[0]
    areas[first] += 1

print(f"RUFF_FINDINGS={len(findings)}")
print(f"RUFF_E4={sum(v for k, v in codes.items() if k.startswith('E4'))}")
print(f"RUFF_E7={sum(v for k, v in codes.items() if k.startswith('E7'))}")
print(f"RUFF_E9={sum(v for k, v in codes.items() if k.startswith('E9'))}")
print(f"RUFF_F={sum(v for k, v in codes.items() if k.startswith('F'))}")
print(f"RUFF_F401_UNUSED_IMPORT={codes.get('F401', 0)}")
print(f"RUFF_F821_UNDEFINED_NAME={codes.get('F821', 0)}")
print(f"RUFF_F841_UNUSED_VARIABLE={codes.get('F841', 0)}")
print(f"RUFF_BOT={areas.get('bot', 0)}")
print(f"RUFF_SCRIPTS={areas.get('scripts', 0)}")
print(f"RUFF_TESTS={areas.get('tests', 0)}")

print("RUFF_CODES=" + (",".join(f"{code}:{count}" for code, count in sorted(codes.items())) or "NONE"))

for code, path, row, column, message in sorted(findings)[:80]:
    print(f"RUFF {code} {path}:{row}:{column} | {message}")

print("DZ_RUFF_BASELINE_CLEAN" if not findings else "DZ_RUFF_BASELINE_FINDINGS_REQUIRE_TRIAGE")
'@

$SummaryScript | & $Py - $Root $Report
if ($LASTEXITCODE -ne 0) {
    throw "Ruff report summarization failed"
}

Write-Host ""
Write-Host "Report stored outside repository:" -ForegroundColor DarkGray
Write-Host $Report -ForegroundColor DarkGray
Write-Host "Baseline mode: no --fix, no formatter, no suppressions, no enforcement yet." -ForegroundColor Yellow

if (-not $KeepReport) {
    Write-Host "Report remains in TEMP for Tooling 4.2 triage." -ForegroundColor DarkGray
}
