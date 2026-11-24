## Decisions

- **`cmd /c` wrapper over a `.exe` shim**: keeps a single launcher script and no build step; the installer detects `.cmd`/`.bat` by extension.
- **HKCU\Environment over a PowerShell profile**: applies to every process (GUI-launched clients included) without execution-policy concerns; a `WM_SETTINGCHANGE` broadcast is sent best-effort.
- **`--home` override skips the registry write** so tests never touch the real user environment.
- Server code is unchanged: it already uses `pathlib` and explicit UTF-8.
