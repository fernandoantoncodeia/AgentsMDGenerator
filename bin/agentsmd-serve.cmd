@echo off
rem Launch the agentsmd MCP server over stdio from the master repo root (Windows).
rem Self-locating: works regardless of the caller's current directory.
setlocal
cd /d "%~dp0.."
where python >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    python -m agentsmd.server --transport stdio %*
) else (
    py -3 -m agentsmd.server --transport stdio %*
)
exit /b %ERRORLEVEL%
