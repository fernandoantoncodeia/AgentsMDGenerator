## 1. Specs

- [x] 1.1 distribution: ADD Windows launcher + `cmd /c` registration requirements; MODIFY shell-profile requirement for Windows
- [x] 1.2 `openspec validate windows-support --strict`

## 2. Code and docs

- [x] 2.1 Add `bin/agentsmd-serve.cmd`; python fallback in `bin/agentsmd-serve`
- [x] 2.2 `agentsmd/install.py`: `cmd /c` entry for batch launchers; HKCU env var on Windows
- [x] 2.3 Add `install.ps1`
- [x] 2.4 Update INSTALL.md, AGENTS.md, Makefile, update-agents command/skill (.claude + .factory), .gitattributes
- [x] 2.5 Run installer on this machine and smoke-test the launcher over stdio
