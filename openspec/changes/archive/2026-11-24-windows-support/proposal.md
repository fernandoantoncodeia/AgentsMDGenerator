## Why

The installer and server launcher assume a POSIX host: `bin/agentsmd-serve` is a bash script using `python3`, and `agentsmd-install` exports `AGENTSMD_MCP_URL` into `~/.zshrc`/`~/.bashrc`. On Windows the server cannot be launched by MCP clients and the env var is never set.

## What Changes

- Add `bin/agentsmd-serve.cmd` Windows launcher (enters repo root, runs `python -m agentsmd.server`, falls back to `py -3`); make `bin/agentsmd-serve` fall back to `python` when `python3` is unusable.
- `agentsmd-install` registers `.cmd`/`.bat` server commands as `cmd /c <path>` because Windows MCP clients cannot spawn batch files directly.
- On Windows, `agentsmd-install` persists `AGENTSMD_MCP_URL` in the user environment (HKCU) instead of a shell profile.
- Add `install.ps1` one-shot Windows installer; document Windows install in `INSTALL.md`, `AGENTS.md`, `Makefile`, and the `update-agents` command/skill (mirrored in `.claude/` and `.factory/`).
- Pin line endings for launchers in `.gitattributes`.

## Capabilities

### Modified Capabilities
- `agentsmd-distribution`: Windows-aware server registration and environment-variable provisioning.

## Impact

- Code: `agentsmd/install.py`, `bin/`, `install.ps1`, docs, workflow command/skill text.
- Backward compatible on macOS/Linux.
