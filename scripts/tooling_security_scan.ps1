param(
    [switch]$KeepReports
)

$ErrorActionPreference = "Stop"

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

$ConfigPath = Join-Path $Root "tooling\security-tools.json"
$SecurityRequirements = Join-Path $Root "requirements-security.txt"
$ProductionRequirements = Join-Path $Root "requirements.txt"

if (-not (Test-Path $ConfigPath)) {
    throw "Missing tooling/security-tools.json"
}
if (-not (Test-Path $SecurityRequirements)) {
    throw "Missing requirements-security.txt"
}
if (-not (Test-Path $ProductionRequirements)) {
    throw "Missing requirements.txt"
}

$Config = Get-Content $ConfigPath -Raw | ConvertFrom-Json
$Work = Join-Path $env:TEMP "dz-tooling-3-1-security-scan"
$Venv = Join-Path $Work "venv"
$Py = Join-Path $Venv "Scripts\python.exe"
$ChecksumsPath = Join-Path $Work "trivy-checksums.txt"
$TrivyZip = Join-Path $Work $Config.trivy.windows_amd64_asset
$TrivyExtract = Join-Path $Work "trivy"
$TrivyCache = Join-Path $Work "trivy-cache"
$PipAuditReport = Join-Path $Work "pip-audit.json"
$TrivyReport = Join-Path $Work "trivy.json"

if (Test-Path $Work) {
    Remove-Item $Work -Recurse -Force
}
New-Item -ItemType Directory -Path $Work -Force | Out-Null

Write-Host ""
Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "DZ TOOLING 3.1 - SECURITY BASELINE SCAN" -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan

Write-Host ""
Write-Host "[1/5] Installing pinned pip-audit..." -ForegroundColor Cyan
python -m venv $Venv
if ($LASTEXITCODE -ne 0) {
    throw "Could not create isolated security venv"
}

& $Py -m pip install --disable-pip-version-check -r $SecurityRequirements
if ($LASTEXITCODE -ne 0) {
    throw "Could not install pinned security tooling"
}

$PipAuditVersionOutput = (& $Py -m pip_audit --version 2>&1 | Out-String).Trim()
if ($PipAuditVersionOutput -notmatch [regex]::Escape([string]$Config.pip_audit.version)) {
    throw "Unexpected pip-audit version: $PipAuditVersionOutput"
}
Write-Host "[OK] $PipAuditVersionOutput" -ForegroundColor Green

Write-Host ""
Write-Host "[2/5] Auditing production Python requirements..." -ForegroundColor Cyan
& $Py -m pip_audit `
    -r $ProductionRequirements `
    --format json `
    --output $PipAuditReport `
    --progress-spinner off
$PipAuditExit = $LASTEXITCODE

if (-not (Test-Path $PipAuditReport)) {
    throw "pip-audit did not produce a JSON report"
}
if ($PipAuditExit -notin @(0, 1)) {
    throw "pip-audit failed operationally with exit code $PipAuditExit"
}

Write-Host ""
Write-Host "[3/5] Downloading pinned Trivy trust chain..." -ForegroundColor Cyan
Invoke-WebRequest -UseBasicParsing -Uri $Config.trivy.checksums_url -OutFile $ChecksumsPath

$ChecksumsHash = (Get-FileHash -Algorithm SHA256 $ChecksumsPath).Hash.ToLower()
$ExpectedChecksumsHash = ([string]$Config.trivy.checksums_sha256).ToLower()
if ($ChecksumsHash -ne $ExpectedChecksumsHash) {
    throw "Trivy official checksum manifest SHA256 mismatch"
}

$AssetName = [string]$Config.trivy.windows_amd64_asset
$ChecksumLine = Get-Content $ChecksumsPath | Where-Object {
    $_ -match ([regex]::Escape($AssetName) + '$')
} | Select-Object -First 1

if (-not $ChecksumLine) {
    throw "Pinned Trivy Windows asset was not found in official checksum manifest"
}

$ExpectedAssetHash = (($ChecksumLine -split '\s+')[0]).Trim().ToLower()
if ($ExpectedAssetHash -notmatch '^[a-f0-9]{64}$') {
    throw "Official Trivy asset checksum is malformed"
}

Invoke-WebRequest -UseBasicParsing -Uri $Config.trivy.windows_amd64_url -OutFile $TrivyZip
$ActualAssetHash = (Get-FileHash -Algorithm SHA256 $TrivyZip).Hash.ToLower()
if ($ActualAssetHash -ne $ExpectedAssetHash) {
    throw "Downloaded Trivy archive SHA256 mismatch"
}

Expand-Archive -Path $TrivyZip -DestinationPath $TrivyExtract -Force
$TrivyExe = Get-ChildItem -Path $TrivyExtract -Filter "trivy.exe" -Recurse | Select-Object -First 1
if (-not $TrivyExe) {
    throw "trivy.exe was not found in verified archive"
}

$TrivyVersionOutput = (& $TrivyExe.FullName --version 2>&1 | Out-String).Trim()
if ($TrivyVersionOutput -notmatch [regex]::Escape([string]$Config.trivy.version)) {
    throw "Unexpected Trivy version: $TrivyVersionOutput"
}
Write-Host "[OK] Verified Trivy $($Config.trivy.version) archive" -ForegroundColor Green

Write-Host ""
Write-Host "[4/5] Trivy filesystem vulnerability / misconfiguration / secret scan..." -ForegroundColor Cyan
& $TrivyExe.FullName fs `
    --cache-dir $TrivyCache `
    --scanners vuln,misconfig,secret `
    --severity HIGH,CRITICAL `
    --format json `
    --output $TrivyReport `
    --exit-code 0 `
    --skip-dirs .git `
    --skip-dirs node_modules `
    .
$TrivyExit = $LASTEXITCODE

if ($TrivyExit -ne 0) {
    throw "Trivy failed operationally with exit code $TrivyExit"
}
if (-not (Test-Path $TrivyReport)) {
    throw "Trivy did not produce a JSON report"
}

Write-Host ""
Write-Host "[5/5] Safe finding summary..." -ForegroundColor Cyan

$SummaryScript = @'
import json
import sys
from pathlib import Path

pip_path = Path(sys.argv[1])
trivy_path = Path(sys.argv[2])

with pip_path.open("r", encoding="utf-8") as fh:
    pip_data = json.load(fh)
with trivy_path.open("r", encoding="utf-8") as fh:
    trivy_data = json.load(fh)

if isinstance(pip_data, dict):
    dependencies = pip_data.get("dependencies") or []
elif isinstance(pip_data, list):
    dependencies = pip_data
else:
    dependencies = []

pip_findings = []
for dep in dependencies:
    if not isinstance(dep, dict):
        continue
    name = str(dep.get("name") or "unknown")
    version = str(dep.get("version") or "unknown")
    for vuln in dep.get("vulns") or []:
        if not isinstance(vuln, dict):
            continue
        pip_findings.append((name, version, str(vuln.get("id") or "UNKNOWN")))

trivy_vulns = []
trivy_misconfigs = []
trivy_secrets = []
for result in (trivy_data.get("Results") or []) if isinstance(trivy_data, dict) else []:
    if not isinstance(result, dict):
        continue
    target = str(result.get("Target") or "unknown")
    for item in result.get("Vulnerabilities") or []:
        if isinstance(item, dict):
            trivy_vulns.append((target, str(item.get("VulnerabilityID") or "UNKNOWN"), str(item.get("Severity") or "UNKNOWN")))
    for item in result.get("Misconfigurations") or []:
        if isinstance(item, dict):
            trivy_misconfigs.append((target, str(item.get("ID") or "UNKNOWN"), str(item.get("Severity") or "UNKNOWN")))
    for item in result.get("Secrets") or []:
        if isinstance(item, dict):
            # Never print matched secret content. Only safe metadata.
            trivy_secrets.append((target, str(item.get("RuleID") or item.get("Category") or "SECRET"), str(item.get("Severity") or "UNKNOWN")))

print(f"PIP_AUDIT_FINDINGS={len(pip_findings)}")
print(f"TRIVY_VULNERABILITIES={len(trivy_vulns)}")
print(f"TRIVY_MISCONFIGURATIONS={len(trivy_misconfigs)}")
print(f"TRIVY_SECRETS={len(trivy_secrets)}")

for name, version, vuln_id in pip_findings[:20]:
    print(f"PIP {name} {version} {vuln_id}")
for target, vuln_id, severity in trivy_vulns[:20]:
    print(f"TRIVY_VULN {severity} {target} {vuln_id}")
for target, item_id, severity in trivy_misconfigs[:20]:
    print(f"TRIVY_MISCONFIG {severity} {target} {item_id}")
for target, rule_id, severity in trivy_secrets[:20]:
    print(f"TRIVY_SECRET {severity} {target} {rule_id}")

total = len(pip_findings) + len(trivy_vulns) + len(trivy_misconfigs) + len(trivy_secrets)
print(f"DZ_SECURITY_BASELINE_TOTAL={total}")
print("DZ_SECURITY_BASELINE_CLEAN" if total == 0 else "DZ_SECURITY_BASELINE_FINDINGS_REQUIRE_TRIAGE")
'@

$SummaryScript | & $Py - $PipAuditReport $TrivyReport
if ($LASTEXITCODE -ne 0) {
    throw "Security report summarization failed"
}

Write-Host ""
Write-Host "Reports are stored outside the repository:" -ForegroundColor DarkGray
Write-Host $Work -ForegroundColor DarkGray
Write-Host "Baseline mode does not suppress findings and does not enforce exit-on-finding yet." -ForegroundColor Yellow

if (-not $KeepReports) {
    Write-Host "Use -KeepReports only as a documentation flag; reports remain in TEMP for triage." -ForegroundColor DarkGray
}
