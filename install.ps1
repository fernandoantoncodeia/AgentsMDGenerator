# Install the agentsmd MCP server and /update-agents workflow on Windows.
# Usage (from the repo root): powershell -ExecutionPolicy Bypass -File .\install.ps1 [-Tool both|claude|factory] [-NoShellEnv]
param(
    [ValidateSet('both', 'claude', 'factory')][string]$Tool = 'both',
    [switch]$NoShellEnv
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$py = if (Get-Command python -ErrorAction SilentlyContinue) { 'python' } elseif (Get-Command py -ErrorAction SilentlyContinue) { 'py' } else { throw 'Python 3.11+ not found on PATH' }
$pyArgs = if ($py -eq 'py') { @('-3') } else { @() }

& $py @pyArgs -m pip install -e $root
if ($LASTEXITCODE -ne 0) { throw 'pip install failed' }

$installArgs = @('-m', 'agentsmd.install', '--tool', $Tool, '--server-command', (Join-Path $root 'bin\agentsmd-serve.cmd'))
if ($NoShellEnv) { $installArgs += '--no-shell-env' }
& $py @pyArgs @installArgs
if ($LASTEXITCODE -ne 0) { throw 'agentsmd-install failed' }
