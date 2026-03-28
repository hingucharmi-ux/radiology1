$ErrorActionPreference = 'Stop'
$backendRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

# Pick python from venv if available
$python = Join-Path $backendRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { $python = 'python' }

# Resolve npm.cmd
$npmCmd = (Get-Command npm.cmd -ErrorAction SilentlyContinue)
if (-not $npmCmd) { throw 'npm.cmd not found in PATH. Please install Node.js or reopen terminal.' }

# Start FastAPI if port 8000 is free
$portInUse = Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue
if ($portInUse) {
  Write-Host 'FastAPI already running on port 8000.'
} else {
  Start-Process -NoNewWindow -FilePath $python -ArgumentList '-m','uvicorn','app.main:app','--host','0.0.0.0','--port','8000' -WorkingDirectory $backendRoot
  Write-Host 'FastAPI started: http://localhost:8000/docs'
}

# Start UI from the correct folder
$uiRoot = Join-Path $backendRoot 'radiology-ui'
Start-Process -NoNewWindow -FilePath $npmCmd.Source -ArgumentList 'run','app:full' -WorkingDirectory $uiRoot
Write-Host 'UI started: http://localhost:5173'
