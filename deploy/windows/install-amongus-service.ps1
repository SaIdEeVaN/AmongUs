<#
.SYNOPSIS
    Install or uninstall the Among Us Live Event server as a Windows service using NSSM.

.DESCRIPTION
    Configures a single authoritative server process (`python -m amongus serve`)
    with auto-restart on failure and rotating log files. Matches the single-writer
    constraint of SQLite + in-process clock.

    Use -DryRun to preview every NSSM command without installing anything or
    requiring Administrator rights.
    Use -Uninstall to stop and remove the service while keeping event data and logs.

.EXAMPLE
    .\deploy\windows\install-amongus-service.ps1 -PackDir C:\secure\private-pack -DataDir C:\amongus-data -StandbyDir E:\amongus-backup -DryRun

.EXAMPLE
    .\deploy\windows\install-amongus-service.ps1 -PackDir C:\secure\private-pack -DataDir C:\amongus-data -StandbyDir E:\amongus-backup

.EXAMPLE
    .\deploy\windows\install-amongus-service.ps1 -Uninstall
#>
[CmdletBinding()]
param(
    [string]$ServiceName = "AmongUsLive",
    [string]$RepoDir = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path,
    [string]$PythonExe = "",
    [string]$DataDir = "",
    [string]$PackDir = "",
    [string]$StandbyDir = "",
    [string]$BindHost = "0.0.0.0",
    [int]$Port = 8000,
    [ValidateSet("docker", "local", "auto")]
    [string]$Runner = "docker",
    [string]$LogDir = "",
    [string]$NssmPath = "nssm",
    [switch]$DryRun,
    [switch]$Uninstall
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Test-IsAdmin {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Resolve-Nssm {
    param([string]$Candidate)
    if (Test-Path -LiteralPath $Candidate) {
        return (Resolve-Path -LiteralPath $Candidate).Path
    }
    $cmd = Get-Command -Name $Candidate -ErrorAction SilentlyContinue
    if ($cmd) {
        return $cmd.Source
    }
    return $null
}

function Invoke-Nssm {
    param(
        [string]$Bin,
        [string[]]$Arguments,
        [switch]$Dry
    )
    $rendered = ($Arguments | ForEach-Object {
        if ($_ -match '\s') { '"' + $_ + '"' } else { $_ }
    }) -join ' '
    if ($Dry) {
        Write-Host "[DRY-RUN] $Bin $rendered"
        return
    }
    & $Bin @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "NSSM command failed (exit $LASTEXITCODE): $Bin $rendered"
    }
}

if (-not $PythonExe) {
    $PythonExe = Join-Path $RepoDir ".venv\Scripts\python.exe"
}
if (-not $DataDir) {
    $DataDir = Join-Path $RepoDir "data"
}
if (-not $PackDir) {
    $PackDir = Join-Path $RepoDir "pack"
}
if (-not $LogDir) {
    $LogDir = Join-Path $DataDir "logs"
}

$resolvedNssm = Resolve-Nssm -Candidate $NssmPath
if (-not $DryRun) {
    if (-not (Test-IsAdmin)) {
        throw "Administrator privileges are required to install or uninstall a Windows service. Re-run PowerShell as Administrator (or pass -DryRun to preview)."
    }
    if (-not $resolvedNssm) {
        throw "nssm.exe was not found on PATH or at '$NssmPath'. Copy nssm.exe offline to the server laptop or pass -NssmPath."
    }
} elseif (-not $resolvedNssm) {
    $resolvedNssm = $NssmPath
}

if ($Uninstall) {
    Write-Host "Uninstalling Windows service '$ServiceName' (data and logs will NOT be deleted)..."
    if ($DryRun) {
        Invoke-Nssm -Bin $resolvedNssm -Arguments @("stop", $ServiceName) -Dry
        Invoke-Nssm -Bin $resolvedNssm -Arguments @("remove", $ServiceName, "confirm") -Dry
    } else {
        $existing = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
        if (-not $existing) {
            Write-Host "Service '$ServiceName' is not installed. Nothing to remove."
            exit 0
        }
        if ($existing.Status -ne "Stopped") {
            & $resolvedNssm stop $ServiceName
        }
        Invoke-Nssm -Bin $resolvedNssm -Arguments @("remove", $ServiceName, "confirm")
    }
    Write-Host "Done. Data directory left intact at: $DataDir"
    exit 0
}

if (-not $DryRun) {
    if (-not (Test-Path -LiteralPath $PythonExe)) {
        throw "Python executable not found: $PythonExe"
    }
    if (-not (Test-Path -LiteralPath (Join-Path $PackDir "manifest.json"))) {
        throw "Content pack manifest.json not found under: $PackDir"
    }
    $existing = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
    if ($existing) {
        throw "Service '$ServiceName' already exists. Run with -Uninstall first before reinstalling."
    }
    New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
    New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
}

$appArgs = "-m amongus serve --host $BindHost --port $Port --data `"$DataDir`" --pack `"$PackDir`""
$stdoutLog = Join-Path $LogDir "amongus-stdout.log"
$stderrLog = Join-Path $LogDir "amongus-stderr.log"
$envLines = @(
    "PYTHONUNBUFFERED=1"
    "AMONGUS_RUNNER=$Runner"
    "AMONGUS_DATA=$DataDir"
    "AMONGUS_PACK=$PackDir"
)
if ($StandbyDir) {
    $envLines += "AMONGUS_STANDBY_DIR=$StandbyDir"
}

Write-Host "Configuring single-process Windows service '$ServiceName'..."
Invoke-Nssm -Bin $resolvedNssm -Arguments @("install", $ServiceName, $PythonExe) -Dry:$DryRun
Invoke-Nssm -Bin $resolvedNssm -Arguments @("set", $ServiceName, "AppParameters", $appArgs) -Dry:$DryRun
Invoke-Nssm -Bin $resolvedNssm -Arguments @("set", $ServiceName, "AppDirectory", $RepoDir) -Dry:$DryRun
Invoke-Nssm -Bin $resolvedNssm -Arguments @("set", $ServiceName, "DisplayName", "Among Us Live Event Server") -Dry:$DryRun
Invoke-Nssm -Bin $resolvedNssm -Arguments @("set", $ServiceName, "Description", "Single authoritative game server for the Among Us live coding event.") -Dry:$DryRun
Invoke-Nssm -Bin $resolvedNssm -Arguments @("set", $ServiceName, "Start", "SERVICE_AUTO_START") -Dry:$DryRun
Invoke-Nssm -Bin $resolvedNssm -Arguments @("set", $ServiceName, "AppExit", "Default", "Restart") -Dry:$DryRun
Invoke-Nssm -Bin $resolvedNssm -Arguments @("set", $ServiceName, "AppRestartDelay", "3000") -Dry:$DryRun
Invoke-Nssm -Bin $resolvedNssm -Arguments @("set", $ServiceName, "AppStopMethodConsole", "15000") -Dry:$DryRun
Invoke-Nssm -Bin $resolvedNssm -Arguments @("set", $ServiceName, "AppStdout", $stdoutLog) -Dry:$DryRun
Invoke-Nssm -Bin $resolvedNssm -Arguments @("set", $ServiceName, "AppStderr", $stderrLog) -Dry:$DryRun
Invoke-Nssm -Bin $resolvedNssm -Arguments @("set", $ServiceName, "AppRotateFiles", "1") -Dry:$DryRun
Invoke-Nssm -Bin $resolvedNssm -Arguments @("set", $ServiceName, "AppRotateOnline", "1") -Dry:$DryRun
Invoke-Nssm -Bin $resolvedNssm -Arguments @("set", $ServiceName, "AppRotateBytes", "10485760") -Dry:$DryRun
$envArgs = @("set", $ServiceName, "AppEnvironmentExtra") + $envLines
Invoke-Nssm -Bin $resolvedNssm -Arguments $envArgs -Dry:$DryRun

if ($Runner -eq "docker") {
    Write-Host "NOTE: Ensure Docker Desktop/Engine starts on boot and the 'amongus-sandbox' image is loaded before starting the service."
}
Write-Host ""
if ($DryRun) {
    Write-Host "Dry run complete. No service was installed."
} else {
    Write-Host "Service '$ServiceName' installed (not started automatically so you can review settings first)."
    Write-Host "Start it with:   nssm start $ServiceName"
    Write-Host "Check health:    Invoke-RestMethod http://127.0.0.1:$Port/api/ready"
    Write-Host "Logs:            $stdoutLog  |  $stderrLog"
    Write-Host "Uninstall with:  .\deploy\windows\install-amongus-service.ps1 -ServiceName $ServiceName -Uninstall"
}
