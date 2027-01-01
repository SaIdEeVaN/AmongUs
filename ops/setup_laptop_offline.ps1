<#
.SYNOPSIS
    Offline setup for a Windows team laptop (installs wheels with no internet and runs `ship doctor`).

.DESCRIPTION
    Prepares a team laptop without internet access:
      1. Verifies Python 3.11 or 3.12 and Git are installed.
      2. Installs pytest and pytest-timeout strictly offline from -WheelsDir
         (`pip install --no-index --find-links`).
      3. Copies `ship.py` into -InstallDir (default: $HOME\.ship-cli) if provided.
      4. Runs `ship.doctor()` (from `ship/ship.py`, untouched) and saves a JSON
         report named `<Label>-<HOSTNAME>.json` into -ReportDir (e.g. a USB stick)
         so organizers can merge every laptop's result with `ops/collect_doctor.py`.

    Use -DryRun to preview actions without installing packages or writing files.

.EXAMPLE
    .\ops\setup_laptop_offline.ps1 -WheelsDir E:\wheels -ShipPy E:\ship.py -ReportDir E:\doctor-reports -Label T07

.EXAMPLE
    .\ops\setup_laptop_offline.ps1 -WheelsDir E:\wheels -DryRun
#>
[CmdletBinding()]
param(
    [string]$WheelsDir = "",
    [string]$ShipPy = (Join-Path (Resolve-Path (Join-Path $PSScriptRoot "..")).Path "ship\ship.py"),
    [string]$InstallDir = (Join-Path $env:USERPROFILE ".ship-cli"),
    [string]$ReportDir = "",
    [string]$Label = "",
    [string]$PythonExe = "python",
    [switch]$StrictOffline,
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not $Label) {
    $Label = $env:COMPUTERNAME
}

Write-Host "=== Among Us Offline Team Laptop Setup ==="
Write-Host "Laptop label: $Label"

# 1. Check Python version (3.11 or 3.12 required)
$pyCmd = Get-Command -Name $PythonExe -ErrorAction SilentlyContinue
if (-not $pyCmd -and (Test-Path -LiteralPath $PythonExe)) {
    $resolvedPython = (Resolve-Path -LiteralPath $PythonExe).Path
} elseif ($pyCmd) {
    $resolvedPython = $pyCmd.Source
} else {
    throw "Python executable not found: $PythonExe. Install Python 3.12 from the offline installer first."
}

$verCheck = & $resolvedPython -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ($LASTEXITCODE -ne 0) {
    throw "Failed to run Python at $resolvedPython"
}
$verParts = $verCheck.Trim().Split(".")
$major = [int]$verParts[0]
$minor = [int]$verParts[1]
Write-Host "Python found: $verCheck ($resolvedPython)"
if ($major -lt 3 -or ($major -eq 3 -and $minor -lt 11)) {
    throw "Python 3.11 or 3.12 is required (found $verCheck)."
}

# 2. Check Git
$gitCmd = Get-Command -Name "git" -ErrorAction SilentlyContinue
if ($gitCmd) {
    $gitVer = (& git --version).Trim()
    Write-Host "Git found: $gitVer"
} else {
    Write-Warning "Git is NOT installed. Install Git for Windows from the offline installer so patches can be applied."
}

# 3. Install offline Python wheels (team laptop only needs pytest + pytest-timeout)
if ($WheelsDir) {
    if (-not $DryRun -and -not (Test-Path -LiteralPath $WheelsDir)) {
        throw "Wheels folder not found: $WheelsDir"
    }
    $pipArgs = @("-m", "pip", "install", "--no-index", "--find-links", $WheelsDir, "pytest", "pytest-timeout")
    if ($DryRun) {
        Write-Host "[DRY-RUN] $resolvedPython $($pipArgs -join ' ')"
    } else {
        Write-Host "Installing pytest and pytest-timeout offline from $WheelsDir..."
        & $resolvedPython @pipArgs
        if ($LASTEXITCODE -ne 0) {
            throw "Offline pip install failed (exit $LASTEXITCODE). Check that matching Windows/Python wheels exist in $WheelsDir."
        }
    }
} else {
    Write-Host "No -WheelsDir supplied; skipping offline pip install (ship doctor will still verify pytest)."
}

# 4. Copy ship.py locally if available
$targetShip = Join-Path $InstallDir "ship.py"
if ($DryRun) {
    Write-Host "[DRY-RUN] Copy $ShipPy -> $targetShip"
} else {
    if (-not (Test-Path -LiteralPath $ShipPy)) {
        throw "ship.py not found: $ShipPy"
    }
    New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
    Copy-Item -LiteralPath $ShipPy -Destination $targetShip -Force
    Write-Host "Copied ship.py to $targetShip"
}

# 5. Run ship.doctor() via Python and optionally save JSON report
$strictFlag = if ($StrictOffline) { "True" } else { "False" }
$safeLabel = ($Label -replace '[^A-Za-z0-9_.-]', '_')
$reportFile = ""
if ($ReportDir) {
    $reportFile = Join-Path $ReportDir "$safeLabel-$env:COMPUTERNAME.json"
}

if ($DryRun) {
    Write-Host "[DRY-RUN] Run ship.doctor(strict=$strictFlag) from $ShipPy"
    if ($reportFile) {
        Write-Host "[DRY-RUN] Save JSON doctor report to $reportFile"
    }
    Write-Host "Dry run complete. No files were changed."
    exit 0
}

if ($ReportDir) {
    New-Item -ItemType Directory -Force -Path $ReportDir | Out-Null
}

$pySnippet = @'
import importlib.util, json, platform, sys, time
from pathlib import Path

ship_path = Path(sys.argv[1])
strict = sys.argv[2] == "True"
label = sys.argv[3]
report_out = sys.argv[4]

spec = importlib.util.spec_from_file_location("ship_cli", ship_path)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

report = mod.doctor(mod.Ship(), strict=strict)
report["laptop"] = label
report["hostname"] = platform.node()
report["collected_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")

for check in report["checks"]:
    mark = "PASS" if check["ok"] and not check["warn"] else ("WARN" if check["ok"] or check["warn"] else "FAIL")
    print("  %-4s  %-16s %s" % (mark, check["name"], check["detail"]))
print("\nDOCTOR: %s" % ("PASS" if report["ok"] else "FAIL"))

if report_out:
    out_path = Path(report_out)
    tmp_path = out_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    tmp_path.replace(out_path)
    print("Saved report: %s" % out_path)

sys.exit(0 if report["ok"] else 1)
'@

$doctorExit = 0
& $resolvedPython -c $pySnippet $targetShip $strictFlag $Label $reportFile
$doctorExit = $LASTEXITCODE
exit $doctorExit
