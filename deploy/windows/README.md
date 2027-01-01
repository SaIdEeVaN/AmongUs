# Windows Service Setup (NSSM)

Runs a **single authoritative** `python -m amongus serve` process on Windows using NSSM (Non-Sucking Service Manager), with auto-restart on crash and rotating logs.

> **Important:** Do not run two copies of the server against the same data folder.
> Windows as the event server has not been tested in a full 66-laptop live run—rehearse on the actual Windows server laptop before event day.

## Prerequisites (prepare while online)

1. Download `nssm.exe` (64-bit) ahead of time and store it on your organizer USB/laptop (no internet is needed on event day).
2. Ensure Python 3.11 or 3.12 and the project `.venv` are installed offline (`ops/setup_laptop_offline.ps1`).
3. Ensure Docker is installed and the `amongus-sandbox` image is loaded (`docker image inspect amongus-sandbox`) if using `-Runner docker`.
4. Use your **private** content pack folder, never the public sample pack for a real event.

## Preview first (no Admin needed)

```powershell
.\deploy\windows\install-amongus-service.ps1 `
  -PackDir C:\secure\private-pack `
  -DataDir C:\amongus-data `
  -StandbyDir E:\amongus-backup `
  -Runner docker `
  -DryRun
```

## Install

Open **PowerShell as Administrator** and run:

```powershell
.\deploy\windows\install-amongus-service.ps1 `
  -NssmPath C:\tools\nssm\nssm.exe `
  -PackDir C:\secure\private-pack `
  -DataDir C:\amongus-data `
  -StandbyDir E:\amongus-backup `
  -ServiceAccount .\AmongUsSvc `
  -LockPermissions `
  -Runner docker
```

Passing `-ServiceAccount` avoids running the server as `LocalSystem` (you will be prompted securely for the account password; it is never printed to logs). Passing `-LockPermissions` disables inherited ACLs on `DataDir` and `LogDir` via `icacls /inheritance:r` and grants full control only to `SYSTEM`, `Administrators`, and the service account.

Ensure the dedicated account has the **Log on as a service** right, read access to `PackDir` and the repo, and access to Docker (`docker-users` group when using Docker Desktop) before starting the service.

The script installs the service without starting it so you can double-check settings first.

Start and verify:

```powershell
nssm start AmongUsLive
nssm status AmongUsLive
Invoke-RestMethod http://127.0.0.1:8000/api/ready
```

Check logs in `C:\amongus-data\logs\amongus-stdout.log` and `amongus-stderr.log` (auto-rotated at 10 MB).

## Stop / Restart

```powershell
nssm stop AmongUsLive
nssm restart AmongUsLive
```

## Uninstall

The uninstall command stops and removes only the Windows service. **Your event database, backups, secrets, and logs are NOT deleted.**

Using the script (Administrator PowerShell):

```powershell
.\deploy\windows\install-amongus-service.ps1 -ServiceName AmongUsLive -NssmPath C:\tools\nssm\nssm.exe -Uninstall
```

Or manually:

```powershell
nssm stop AmongUsLive
nssm remove AmongUsLive confirm
```

To remove files manually after the event is archived and exported, delete your log/temp folders only after verifying your final CSV exports and sealed backups.

## Untested note

- Syntax and `-DryRun` preview were verified in PowerShell on Windows.
- Live install/start/auto-restart/uninstall require Administrator rights and `nssm.exe`, so they must be tested on the real Windows server laptop.
