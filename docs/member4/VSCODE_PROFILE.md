# Locked VS Code Profile (Python Extension Only, AI Off)

Every team laptop using VS Code should have **only** the Python extension (`ms-python.python`) and all AI / inline-completion features disabled.

## Allowed extension

- `ms-python.python` (install from a `.vsix` downloaded ahead of time for offline setup)

Do **not** install AI assistants, chat extensions, autocomplete extensions, or remote tunnel extensions. `ship doctor` checks `code --list-extensions` and fails if any known AI extension is present.

## Settings file

Copy [vscode-profile-settings.json](vscode-profile-settings.json) into the team laptop's VS Code user settings:

- **Windows path:** `%APPDATA%\Code\User\settings.json`
- **Or create a named profile:** Command Palette (`Ctrl+Shift+P`) → **Profiles: Create Profile** → name it `OrbitMart` → copy the settings into that profile's `settings.json`.

Key protections in the settings file:
- `chat.disableAIFeatures: true` and `chat.commandCenter.enabled: false`
- `github.copilot.enable: { "*": false }` and `github.copilot.editor.enableAutoCompletions: false`
- `editor.inlineSuggest.enabled: false`
- `extensions.autoUpdate: false`, `extensions.autoCheckUpdates: false`, `update.mode: "none"` (offline-safe)
- `telemetry.telemetryLevel: "off"`
- `files.eol: "\n"` (matches `git` and `ship.py` patch formatting)

## Offline install steps (Windows)

While you still have internet (by T-2):
1. Download the offline `.vsix` for `ms-python.python` matching your VS Code version.
2. Save it alongside your Python wheels on the setup USB.

On each team laptop (offline):
```powershell
# Uninstall any AI extensions first (example check)
code --list-extensions

# Install only the Python extension offline
code --install-extension E:\vscode\ms-python.python.vsix

# Apply locked settings (back up existing settings first if needed)
Copy-Item docs\member4\vscode-profile-settings.json "$env:APPDATA\Code\User\settings.json" -Force

# Verify with ship doctor
python ship.py doctor
```

## Event-day check

Run `code --list-extensions` on a spot check of laptops (and confirm `VS Code profile` shows `PASS` in the collected `ship doctor` CSV from `ops/collect_doctor.py`).
